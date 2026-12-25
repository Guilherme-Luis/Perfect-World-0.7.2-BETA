"""Perfect World (2005 open beta, client 0x702) local server emulator."""
import argparse, asyncio, json, logging, os, sys
from .db import DB
from .session import Session
from .world import World

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_CFG = {
    'host': '127.0.0.1',
    'port': 29000,
    # spawn: x, y, z, worldtag  (祖龙城南 / Archosaur south gate, from maps/world/world_targets.txt)
    'spawn': [1631.274, 219.666, 816.075, 1],
    'err_dup_name': 24,
    'err_no_slot': 25,
}


class Server:
    def __init__(self, cfg, verbose):
        self.cfg = cfg
        self.verbose = verbose
        self.data_dir = os.path.join(HERE, 'data')
        self.client_dir = os.path.abspath(os.path.join(HERE, '..', cfg.get('client_dir', 'pw-2005')))
        os.makedirs(self.data_dir, exist_ok=True)
        self.db = DB(os.path.join(self.data_dir, 'pw.db'))
        self.world = World(self)

    async def handle(self, reader, writer):
        await Session(self, reader, writer).run()

    async def serve(self):
        srv = await asyncio.start_server(self.handle, self.cfg['host'], self.cfg['port'])
        logging.getLogger('main').info('listening on %s:%d', self.cfg['host'], self.cfg['port'])
        async with srv:
            await srv.serve_forever()


def load_cfg():
    path = os.path.join(HERE, 'config.json')
    cfg = dict(DEFAULT_CFG)
    if os.path.exists(path):
        cfg.update(json.load(open(path, encoding='utf-8')))
    else:
        json.dump(DEFAULT_CFG, open(path, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-v', '--verbose', action='store_true', help='log every packet')
    a = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
    handlers = [logging.StreamHandler(sys.stdout),
                logging.FileHandler(os.path.join(HERE, 'logs', 'server.log'), encoding='utf-8')]
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(name)-5s %(message)s', handlers=handlers)
    srv = Server(load_cfg(), a.verbose)
    try:
        asyncio.run(srv.serve())
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
