from pathlib import Path
import uvicorn
from mesh.api import build


if __name__ == '__main__':
    folder = Path(__file__).parent / '.runtime'
    folder.mkdir(exist_ok=True)
    uvicorn.run(build(folder / 'mesh.db'), host='127.0.0.1', port=8765)
