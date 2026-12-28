import asyncio
import json
import secrets
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .checks import fixture
from .engine import Engine
from .directory import directory_router
from .limits import BodyLimit, RequestBudgets
from .agents.tools import OPTIONS
from .common import Refused, require
from .config import FRONTEND



class Login(BaseModel, extra='forbid'):
    name: str = Field(min_length=2, max_length=32)
    password: SecretStr = Field(min_length=8, max_length=128)
    signup: bool = Field(default=False, strict=True)


class Profile(BaseModel, extra='forbid'):
    name: str
    skill: str | None = None
    skills: list[str] | None = Field(default=None, min_length=1, max_length=3)
    extras: list[str] | None = Field(default=None, max_length=3)
    purpose: str
    public: bool = Field(default=False, strict=True)


class Permissions(BaseModel, extra='forbid'):
    extras: list[str] | None = Field(default=None, max_length=3)
    skills: list[str] = Field(min_length=1, max_length=3)


class Toggle(BaseModel, extra='forbid'):
    active: bool = Field(strict=True)


class Ping(BaseModel, extra='forbid'):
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
    gemini: bool = Field(default=False, strict=True)
    scenario: str = 'sales'
    goal: str = Field(default='Reconcile daily sales',max_length=180)
    reported: int = Field(default=2000,ge=0,le=10000000)
    refund: int = Field(default=300,ge=1,le=10000000)


def build(path=':memory:', delay=1, *, public_host=None):
    n = Engine(path, delay)
    pending = {}
    budgets = RequestBudgets()

    def reserve(actor, *operations):
        wait = budgets.admit(actor, *operations)
        if wait:
            raise HTTPException(429, f'Request limit reached. Retry in {wait} seconds.',
                                headers={'Retry-After': str(wait)})

    @asynccontextmanager
    async def lifespan(app):
        yield
        tasks = list(pending.values())
        for future in tasks:
            future.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await n.gateway.close()
        n.db.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit)
    hosts = [public_host] if public_host else ['localhost', '127.0.0.1', 'testserver']
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.get('/healthz')
    async def health():
        n.db.execute('SELECT 1')
        return {'status': 'ok'}
    templates = Jinja2Templates(directory=str(FRONTEND))
    app.mount('/static', StaticFiles(directory=FRONTEND/'static'), name='static')

    @app.middleware('http')
    async def local_request(request: Request, call_next):
        if public_host and request.method == 'POST' and request.headers.get('origin') != 'https://' + public_host:
            return JSONResponse({'detail': 'Invalid origin'}, status_code=403)
        if request.method != 'GET' and request.headers.get('x-mesh') != '1':
            return JSONResponse({'detail': 'Missing request header'}, status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Default validation responses can echo raw input including credentials.
        return JSONResponse({'detail': 'Check the request fields and values'}, status_code=422)

    @app.exception_handler(Refused)
    async def refused(request, exc):
        return JSONResponse({'detail':str(exc)},status_code=400)

    async def operator(request: Request):
        rows = n.rows('SELECT owner FROM sessions WHERE token=? AND expires>?',
                      request.cookies.get('session'),time.time())
        if not rows:
            raise HTTPException(401,'Sign in to continue')
        return rows[0]['owner']

    app.include_router(directory_router(n, operator))

    @app.get('/')
    async def index(request: Request):
        return templates.TemplateResponse(request=request,name='index.html',context={})

    def session(response, name, password, register):
        token, owner = n.login(name,password,register)
        if register:
            with n.db:
                n.seed(owner)
        response.set_cookie('session',token,httponly=True,secure=bool(public_host),samesite='strict',max_age=28800)
        return {'owner':owner}

    @app.post('/api/login')
    async def login(request: Request, data: Login, response: Response):
        address = request.client.host if request.client else 'local'
        reserve(address, 'signup' if data.signup else 'login')
        try:
            return session(response,data.name,data.password.get_secret_value(),data.signup)
        except Refused:
            detail = 'Unable to register this account' if data.signup else 'Invalid username or password'
            raise HTTPException(400, detail) from None

    @app.post('/api/demo')
    async def demo(request: Request, response: Response):
        reserve(request.client.host if request.client else 'local', 'demo')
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
                    catalog=OPTIONS, gemini=n.gateway.gemini_model if n.gateway.configured else None,
                    agents=agents, model=n.gateway.model or 'Local classifier',
                    runs=n.rows('SELECT id,scenario,state,created FROM runs WHERE owner=? ORDER BY rowid DESC LIMIT 40',owner))

    @app.post('/api/agents')
    async def create(data: Profile,owner=Depends(operator)):
        reserve(owner, 'create')
        with n.db:
            require((data.skill is None) != (data.skills is None), 'Provide either skill or skills')
            skills = data.skills or [data.skill]
            agent = n.create(owner, data.name, data.purpose, skills[0], 'public' if data.public else owner)
            n.set_skills(owner, agent, skills, data.extras)
            return dict(id=agent)

    @app.post('/api/agents/{agent}/skills')
    async def permissions(agent: str, data: Permissions, owner=Depends(operator)):
        reserve(owner, 'permissions')
        with n.db:
            n.set_skills(owner, agent, data.skills, data.extras)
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
        reserve(owner, 'ping')
        n.owned(owner,agent)
        with n.db:
            n.deliver(*n.sign(agent,data.recipient,'ping',data.message))
        return {}

    @app.get('/api/agents/{agent}/private')
    async def private(agent:str, before:int | None=None, owner=Depends(operator)):
        return dict(memory=n.recall(owner,agent,before),messages=n.inbox(owner,agent))

    @app.post('/api/runs')
    async def start(data:Task,owner=Depends(operator)):
        if data.gemini:
            require(n.gateway.configured and data.scenario == 'sales', 'Gemini unavailable for this run')
            reserve(owner, 'run', 'gemini')
        else:
            reserve(owner, 'run')
        rows = (fixture(data.refund) if data.records is None else
                [[e.code, e.kind, e.status, e.amount] for e in data.records])
        run = n.start(owner, data.lead, data.scenario, data.goal, data.reported, rows)
        return schedule(run, data.gemini)

    def schedule(run, gemini):
        task = asyncio.create_task(n.execute(run, gemini))
        pending[run] = task
        def done(finished):
            if pending.get(run) is finished:
                pending.pop(run)
        task.add_done_callback(done)
        return dict(id=run)

    @app.post('/api/runs/{run}/clarify/{choice}')
    async def clarify(run: str, choice: Literal['reconcile', 'audit', 'refunds'], owner=Depends(operator)):
        previous = n.get(run)
        require(previous['owner'] == owner and previous['state'] == 'waiting', 'Run unavailable')
        lead = n.owned(owner, previous['lead'])
        require(lead['active'] and 'coordinate' in lead['skills'], 'Coordinator unavailable')
        require(not n.rows("SELECT 1 FROM runs WHERE owner=? AND state='running'", owner),
                'Stop the current run first')
        reserve(owner, 'run')
        goal = {'reconcile': 'Reconcile daily sales', 'audit': 'Audit ledger entries',
                'refunds': 'Reconcile sales and itemize refunds'}[choice]
        with n.db:
            n.db.execute("UPDATE runs SET state='running',goal=? WHERE id=?", (goal, run))
            n.event(run, 'Goal clarified', goal)
        return schedule(run, False)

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
        r['lead_name'] = n.one('SELECT name FROM agents WHERE id=?', r['lead'])['name']
        r['deliveries'] = n.rows("""SELECT d.job, d.action FROM deliveries d
            JOIN jobs j ON j.id=d.job WHERE j.run=? ORDER BY d.rowid""", run)
        r['report'] = json.loads(r['report']) if r['report'] else None
        r['records'] = json.loads(r['records'])
        return r

    return app
