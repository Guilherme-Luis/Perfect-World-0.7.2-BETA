"""Prepare a Perfect World 0.7.2 (build 1137) client to use the local server.  Safe to run many times.

The client is NOT part of this repository: install it yourself into ./pw-2005 (see README).
Changes made (the originals are kept next to the files and RestaurarClienteOriginal.bat puts them back):
  element/dbserver.conf                 address 221.192.136.1 -> 127.0.0.1        (copy: dbserver.conf.orig)
  element/configs.pck                   configs\\serverlist.txt = "Servidor Local<TAB>29000:127.0.0.1"
                                                                                  (copy: configs.pck.bak)
  element/userdata/SystemSettings.ini   window mode 1024x768 (only when the file does not exist yet)
  element/userdata/currentserver.ini    "Servidor Local" already chosen: without it this beta crashes on its
                                        server selection screen (only when the file does not exist yet)
The game must be started with the argument  game:pw  (as its launcher does), see IniciarJogo.bat.

usage: python tools/setup_client.py [client folder]      (default: ./pw-2005)
"""
import hashlib, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE_SHA256 = {'619163f5adda30c98ecb4b3eebf1bf3d44c4b7b0c618007a0d3b14d4cfe1cdc1',   # 0.7.2 build 1137, as on the CDs
              '62fffe93b85c5312c15cd43c483b44e5b6b9bb9a2c6a38744f97f1f21cda4379'}   # same, launcher check removed
SERVERLIST = b'Servidor Local\t29000:127.0.0.1\r\n'
SETTINGS = '''[Video]
Level = 0
Sight = 0
WaterEffect = 0
SimpleTerrain = 0
TreeDetail = 0
GrassDetail = 0
CloudDetail = 0
Shadow = 0
MipMapBias = 0
FullGlow = 0
SpaceWarp = 0
SunFlare = 0
AdvancedWaterUD = 0
RenderWid = 1024
RenderHei = 768
TexDetail = 0
SoundQuality = 1
FullScreen = 0
WideScreen = 0
VerticalSync = 1
Gamma = 50

[Audio]
SoundVol = 80
MusicVol = 72
'''


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')     # Windows consoles may not show Chinese paths
    client = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'pw-2005'))
    el = os.path.join(client, 'element')
    exe = os.path.join(el, 'elementclient.exe')
    if not os.path.exists(exe):
        print('ERRO: cliente nao encontrado em %s' % el)
        print('Rode tools/install_client.py (instala a partir do zip ou dos CDs do cliente 0.7.2).')
        return 1
    if sha256(exe) not in EXE_SHA256:
        print('AVISO: elementclient.exe nao e o 0.7.2 build 1137 testado; o protocolo pode nao bater.')

    # 1. server address
    conf = os.path.join(el, 'dbserver.conf')
    text = open(conf, 'rb').read()
    if b'127.0.0.1' not in text.split(b'address', 1)[-1].split(b'\n', 1)[0]:
        if not os.path.exists(conf + '.orig'):
            open(conf + '.orig', 'wb').write(text)
        text = re.sub(rb'(?m)^(address\s*=\s*)[0-9.]+', rb'\g<1>127.0.0.1', text, count=1)
        open(conf, 'wb').write(text)
        print('dbserver.conf -> 127.0.0.1')

    # 2. server list inside configs.pck (empty in this beta client)
    pck = os.path.join(el, 'configs.pck')
    pck_tool = os.path.join(ROOT, 'tools', 'pck.py')
    listed = subprocess.run([sys.executable, pck_tool, 'cat', pck, 'configs\\serverlist.txt'],
                            capture_output=True).stdout
    if SERVERLIST.strip() not in listed:
        if not os.path.exists(pck + '.bak'):
            open(pck + '.bak', 'wb').write(open(pck, 'rb').read())
        tmp = os.path.join(ROOT, "server", "client_files", "serverlist.txt")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        open(tmp, 'wb').write(SERVERLIST)
        r = subprocess.run([sys.executable, pck_tool, 'replace', pck, 'configs\\serverlist.txt', tmp])
        if r.returncode:
            print('ERRO ao gravar a lista de servidores em configs.pck')
            return 1
        print('configs.pck -> lista de servidores "Servidor Local" (127.0.0.1:29000)')

    # 3. window mode on the first run
    ini = os.path.join(el, 'userdata', 'SystemSettings.ini')
    if not os.path.exists(ini):
        os.makedirs(os.path.dirname(ini), exist_ok=True)
        open(ini, 'w').write(SETTINGS)
        print('SystemSettings.ini -> janela 1024x768')
    cur = os.path.join(el, 'userdata', 'currentserver.ini')
    if not os.path.exists(cur):
        open(cur, 'wb').write(b'[Server]\r\nCurrentServer = Servidor Local\r\n\r\n')
        print('currentserver.ini -> Servidor Local')
    print('Cliente pronto: %s' % el)
    return 0


if __name__ == '__main__':
    sys.exit(main())
