import asyncio
import json
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .checks import fixture
from .engine import Engine
from .store import Refused, require

WEB = Path(__file__).resolve().parent.parent / 'web'


class Login(BaseModel):
    name: str
    password: SecretStr
    signup: bool = False


class Profile(BaseModel):
    name: str
    skill: str
    purpose: str
    public: bool = False


class Permissions(BaseModel, extra='forbid'):
    skills: list[str] = Field(min_length=1, max_length=3)


class Toggle(BaseModel):
    active: bool


class Ping(BaseModel):
    recipient: str
    message: str = Field(min_length=1,max_length=300)


class Entry(BaseModel, extra='forbid'):
    code: str = Field(pattern=r'^[A-Za-z0-9_-]{1,32}$')
    kind: Literal['sale', 'refund']
    status: Literal['settled', 'pending']
    amount: int = Field(strict=True, ge=1, le=10000000)


class Task(BaseModel, extra='forbid'):
    records: list[Entry] | None = Field(default=None, min_length=1, max_length=250)
    lead: str
    scenario: str = 'sales'
    goal: str = Field(default='Reconcile daily sales',max_length=180)
    reported: int = Field(default=2000,ge=0,le=10000000)
    refund: int = Field(default=300,ge=1,le=10000000)


def build(path=':memory:', delay=1):
    n = Engine(path, delay)
    pending = {}

    @asynccontextmanager
    async def lifespan(app):
        yield
        tasks = list(pending.values())
        for future in tasks:
            future.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        n.db.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1','testserver'])
    templates = Jinja2Templates(directory=str(WEB))
    app.mount('/static', StaticFiles(directory=WEB/'static'), name='static')

    @app.middleware('http')
    async def local_request(request: Request, call_next):
        if request.method != 'GET' and request.headers.get('x-mesh') != '1':
            return Response(status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.exception_handler(Refused)
    async def refused(request, exc):
        return JSONResponse({'detail':str(exc)},status_code=400)

    async def operator(request: Request):
        rows = n.rows('SELECT owner FROM sessions WHERE token=? AND expires>?',
                      request.cookies.get('session'),time.time())
        if not rows:
            raise HTTPException(401,'Sign in to continue')
        return rows[0]['owner']

    @app.get('/')
    async def index(request: Request):
        return templates.TemplateResponse(request=request,name='index.html',context={})

    def session(response, name, password, register):
        token, owner = n.login(name,password,register)
        if register:
            with n.db:
                n.seed(owner)
        response.set_cookie('session',token,httponly=True,samesite='strict',max_age=28800)
        return {'owner':owner}

    @app.post('/api/login')
    async def login(data: Login, response: Response):
        return session(response,data.name,data.password.get_secret_value(),data.signup)

    @app.post('/api/demo')
    async def demo(response: Response):
        return session(response,'demo-'+secrets.token_hex(5),secrets.token_urlsafe(),True)

    @app.post('/api/logout')
    async def logout(request: Request,response: Response):
        with n.db:
            n.db.execute('DELETE FROM sessions WHERE token=?',(request.cookies.get('session'),))
        response.delete_cookie('session')
        return {}

    @app.get('/api/state')
    async def state(owner=Depends(operator)):
        agents = n.peers(owner)
        for a in agents:
            a['ratings'] = {s: n.reputation(a['id'], s) for s in a['skills']}
            a.update(a['ratings'][a['skill']])
            a['mine'] = a['owner']==owner
            a['public'] = a.pop('scope')=='public'
        return dict(name=n.one('SELECT name FROM users WHERE id=?',owner)['name'],
                    agents=agents, model=n.gateway.model or 'Local classifier',
                    runs=n.rows('SELECT id,scenario,state,created FROM runs WHERE owner=? ORDER BY rowid DESC LIMIT 40',owner))

    @app.post('/api/agents')
    async def create(data: Profile,owner=Depends(operator)):
        with n.db:
            return dict(id=n.create(owner,data.name,data.purpose,data.skill,'public' if data.public else owner))

    @app.post('/api/agents/{agent}/skills')
    async def permissions(agent: str, data: Permissions, owner=Depends(operator)):
        with n.db:
            n.set_skills(owner, agent, data.skills)
        return {}

    @app.post('/api/agents/{agent}/status')
    async def status(agent:str,data:Toggle,owner=Depends(operator)):
        with n.db:
            n.enable(owner,agent,data.active)
            if not data.active:
                for row in n.rows("""SELECT id FROM runs WHERE state='running' AND
                  (lead=? OR id IN (SELECT run FROM jobs WHERE agent=? AND state='open'))""",agent,agent):
                    cancel(row['id'],'Owner disabled a participant')
        return {}

    @app.post('/api/agents/{agent}/ping')
    async def ping(agent:str,data:Ping,owner=Depends(operator)):
        n.owned(owner,agent)
        with n.db:
            n.deliver(*n.sign(agent,data.recipient,'ping',data.message))
        return {}

    @app.get('/api/agents/{agent}/private')
    async def private(agent:str,owner=Depends(operator)):
        return dict(memory=n.recall(owner,agent),messages=n.inbox(owner,agent))

    @app.post('/api/runs')
    async def start(data:Task,owner=Depends(operator)):
        rows = (fixture(data.refund) if data.records is None else
                [[e.code, e.kind, e.status, e.amount] for e in data.records])
        run = n.start(owner, data.lead, data.scenario, data.goal, data.reported, rows)
        task = asyncio.create_task(n.execute(run))
        pending[run] = task
        task.add_done_callback(lambda _:pending.pop(run,None))
        return dict(id=run)

    def cancel(run,reason):
        n.close(run,'cancelled',reason)
        if run in pending:
            pending[run].cancel()

    @app.post('/api/runs/{run}/stop')
    async def stop(run:str,owner=Depends(operator)):
        n.stop(owner,run)
        if run in pending:
            pending[run].cancel()
        return {}

    @app.get('/api/runs/{run}')
    async def detail(run:str,owner=Depends(operator)):
        r = n.get(run)
        require(r['owner']==owner,'Private run')
        r['events'] = n.rows('SELECT * FROM events WHERE run=? ORDER BY rowid',run)
        r['jobs'] = n.rows('SELECT jobs.*,agents.name FROM jobs JOIN agents ON agents.id=jobs.agent WHERE run=? ORDER BY jobs.rowid',run)
        r['report'] = json.loads(r['report']) if r['report'] else None
        r['records'] = json.loads(r['records'])
        return r

    return app

