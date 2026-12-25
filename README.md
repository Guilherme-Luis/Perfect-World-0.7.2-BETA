# Perfect World (完美世界) 0.7.2 BETA — estudo de um servidor local

> **Aviso.** Este repositório é um **estudo** de engenharia reversa, sem fins lucrativos, sobre uma versão
> **antiga** do jogo: o beta público chinês de 2005 (cliente 0.7.2, build 1137). Não é afiliado, autorizado
> nem endossado pelos donos do jogo e não há nenhuma intenção comercial.
>
> *Perfect World* (完美世界) foi desenvolvido e publicado pela **Beijing Perfect World**
> (北京完美时空网络技术有限公司, hoje Perfect World Co., Ltd.), com o beta público lançado em novembro de 2005.
> Todos os direitos sobre o jogo, os nomes, as imagens, os modelos, os textos e os arquivos do cliente e do
> servidor pertencem a eles. **Nenhum arquivo do jogo está neste repositório**: aqui estão apenas o código do
> servidor escrito para o estudo, ferramentas, tabelas de dados derivadas e documentação.
>
> **Sobre a versão 1.2.6.** O cliente 0.7.2 não traz a parte do servidor (regras, posições, missões...). Tudo o
> que faltava foi **aproximado** usando como referência um cliente e um servidor da versão 1.2.6 (estrutura dos
> dados, fórmulas e valores ausentes). Arquivos, modelos e animações continuam sendo os da 0.7.2; os trechos de
> código que vieram do 1.2.6 trazem a marca `[1.2.6: função]`. Detalhes em
> [Regras de jogo derivadas do 1.2.6](#regras-de-jogo-derivadas-do-126).

## Requisitos

- **Windows** (o cliente de 2005 é um executável Windows de 32 bits; testado no Windows 11).
- **Python 3.10 ou mais novo** no PATH (`py` ou `python`). O servidor usa só a biblioteca padrão:
  nada para instalar com `pip`.
- **O cliente do beta público 0.7.2 build 1137** (`完美世界公测客户端`, três CDs `PW_DISK1..3`). Ele não é
  distribuído aqui: use a sua própria cópia. O executável testado tem SHA-256
  `62fffe93b85c5312c15cd43c483b44e5b6b9bb9a2c6a38744f97f1f21cda4379`.

## Como rodar

1. Clone o repositório:
   ```
   git clone https://github.com/Guilherme-Luis/Perfect-World-0.7.2-BETA.git
   ```
2. Instale o cliente dentro dele, na pasta **`pw-2005`**: rode `PW_DISK1\install.exe` e escolha como destino
   `<pasta do repositório>\pw-2005` (o executável fica em `pw-2005\element\elementclient.exe`).
3. Dê dois cliques em **`IniciarJogo.bat`**. Na primeira vez ele prepara o cliente
   (`tools/setup_client.py`, veja [Alterações feitas no cliente](#alterações-feitas-no-cliente)); depois abre o
   servidor numa janela própria e o jogo.
4. No aviso do beta clique em **确定** (OK). Na primeira vez, escolha **Servidor Local** e clique em **选择**.
5. Digite qualquer usuário e senha e clique em **进入游戏**: a conta é criada na hora (o servidor aceita
   qualquer senha). Crie um personagem em **创建角色**, digite o nome, **确定** e depois **进入游戏**.

Para subir só o servidor, use `IniciarServidor.bat` (com `-v` registra cada pacote). Contas, personagens,
posição e configuração da interface ficam em `server/data/pw.db` (SQLite, criado na primeira execução).

O personagem nasce no ponto de nascimento da raça, lido da tabela de classes (`clsconfig`) do banco do
servidor 1.2.6: humanos perto de 剑仙城 (鹏程客栈), bárbaros no 北关营地 (应龙谷) e alados em 落缨村 (羽嘉森林);
as alturas batem exatamente com o terreno da 0.7.2.

## O que funciona

| Parte | Situação |
|---|---|
| Lista de servidores, login e criptografia | ok |
| Listar, criar, apagar e selecionar personagem | ok |
| Entrar no mundo, HUD (HP/MP/nível/atributos) e minimapa | ok |
| Andar, com a posição salva ao sair | ok |
| Chat público e configuração da interface e da ajuda | ok |
| NPCs e monstros nas posições originais (1.479 NPCs, 25.995 monstros) | ok |
| Conversar com NPC (abre a janela de diálogo) | ok |
| Combate corpo a corpo (com animação do golpe), IA (passear, perseguir, atacar), monstros agressivos, EXP, nível, renascimento dos monstros | ok |
| IA dos monstros com as regras do servidor 1.2.6: visão (`sight_range`), esquecer o alvo após `aggro_time` sem apanhar, desistir além de `aggro_range`, voltar para casa a 100 m, pedir ajuda à própria facção — valores da 0.7.2 | ok |
| Morte do jogador e ressurreição ("回到附近城市" leva à cidade/vila mais próxima; pergaminho revive no local) | ok |
| Água: câmera mergulha, barra de fôlego, afogamento (áreas de água importadas do `watermap` do 1.2.6 → `server/data/water.json`) | ok |
| Teletransporte pelo NPC | servidor pronto (serviço 5); a tela de destinos do cliente ainda não lista as cidades — use `!ir` |
| Inventário salvo no banco, drops de itens e dinheiro dos monstros (tabelas reais de drop); o butim cai no chão perto do corpo, reservado 30 s a quem matou (regra do 1.2.6) | ok |
| Usar poções (cura instantânea/gradual), 回城香 (volta à cidade), pergaminho de ressurreição | ok |
| Comprar/vender em NPCs (preços reais do `elements.data`) | implementado, falta testar no jogo |
| Armazém (banqueiro → 普通存储服务, ou `!armazem`): guardar/retirar itens, dinheiro, salvo no banco | ok |
| Correio (banqueiro → 邮件服务): abre a caixa de entrada (vazia); escrever/ler cartas ainda não | parcial |
| Serviço de NPC ainda não implementado (leilão, fabricação...) | o servidor avisa no chat e reabre a janela do NPC; feche-a para liberar o personagem |
| Aprender habilidades no mestre da classe (custos reais de SP/dinheiro/nível extraídos da `elementskill.dll` → `server/data/skills.json`), salvas no banco | ok |
| Usar habilidades: animação, MP, tempo de preparo, recarga e dano (valores das descrições da `elementskill.dll`) | ok — habilidades de dano; buffs/cura/efeitos ainda só fazem a animação |
| Barra de atalhos (F1–F8) | salva ao sair pelo menu do jogo (退出游戏) |
| Armas e armaduras: atributos gerados como no 1.2.6 (`generate_weapon`/`generate_armor`, valores da 0.7.2), equipar/desequipar (clique direito), requisitos, efeito nos atributos, aparência, drops, compra | ok |
| Distribuição de pontos de atributo (janela do personagem, 确定) | ok |
| Jogar itens no chão (da mochila ou equipados) e pegá-los de volta; o item fica 300 s no chão, 30 s reservado ao dono (regras do 1.2.6) | ok |
| Painel "E": meditar (regeneração ×2 como no 1.2.6), 29 emoções, voar com espada voadora/asa (slot 12; a asa gasta MP por segundo), pegar item do chão | ok |
| Voo acelerado (painel "E"): só com espada voadora; soma a velocidade de aceleração e gasta o tempo da espada (no 1.2.6 o tempo só é gasto acelerando) | ok |
| Recarregar a espada voadora: arraste pedras de elemento (一元石…完美石) sobre a espada equipada; cada pedra soma `time_per_element` até o máximo | ok |
| Coleta (minérios, madeira, ervas, baús): 4.427 pontos nas posições do 1.2.6, só os tipos que existem na 0.7.2; precisa da ferramenta do ponto (矿铲, vendida pelos 货郎; baús pedem a chave, que é gasta); tempo, materiais, quantidade, EXP/SP e reaparecimento conforme as regras do 1.2.6 | ok |
| Painel "E": grupo, negociação e barraca (precisam de outros jogadores) | não implementado |
| Ornamentos (colar, anéis, pingente...): atributos gerados como no 1.2.6 (`generate_decoration`), equipar nos slots certos (dois anéis), dano/magia/defesa/esquiva/resistências somados ao personagem | ok |
| Adições aleatórias (附加属性) em armas, armaduras e ornamentos que caem de monstros: quantidade e sorteio do 1.2.6, valores da 0.7.2; as que mudam o próprio item (defesa, dano, resistências, durabilidade, velocidade) e as de atributo do personagem (HP, MP, força, agilidade, precisão, esquiva, resistências, velocidade, crítico...) já têm efeito | ok |
| Missões (quests): aceitar no NPC (serviço 7), quests automáticas, etapas em ordem/aleatórias, matar monstros (contador), coletar itens, falar com NPC e entregar (serviço 8), recompensas (EXP, SP, dinheiro, itens, quest seguinte), desistir, lista salva no banco — dados do `tasks.data` da 0.7.2, regras do `libtask.so` do 1.2.6 | ok (primeira versão) |
| Missões: limites de tempo, missões em grupo, recompensas por escala, itens de missão entregues por NPC (serviço 6) | não implementado |
| Desgaste de durabilidade, outros jogadores | não implementado |

### Regras de jogo derivadas do 1.2.6

O cliente 0.7.2 traz os valores de configuração (classes, ajuste por nível, tabela de EXP, minérios), mas não
as fórmulas do servidor. As fórmulas foram lidas do servidor 1.2.6 (binário `gs` com símbolos) e aplicadas com
os **dados da 0.7.2**. Do 1.2.6 vêm só os valores que a 0.7.2 não tem (atributos base do `ptemplate.conf` e a
perda de EXP do `PLAYER_SECONDLEVEL_CONFIG`):

| Regra | Origem 1.2.6 |
|---|---|
| Atributos por classe e nível (HP, MP, dano, defesa, esquiva, precisão, regeneração, velocidade) | `ptemplate.conf` + `CHARRACTER_CLASS_CONFIG`, `property_policy`, `player_template::__LevelUp` |
| Tabela de EXP, pontos de atributo (5/nível) | `PLAYER_LEVELEXP_CONFIG`, `GetStatusPointPerLevel` |
| Acerto/erro, redução por defesa, dano mínimo 1 | `AttackJudgement`, `GetDamageReduce`, `DoDamage` |
| EXP/SP/dinheiro/itens conforme diferença de nível | `PARAM_ADJUST_CONFIG`, `ReceiveExp`, `DropItemFromData` |
| Regeneração (por segundo, ×4 fora de combate), estado de combate 15 s | `GenHPandMP`, `SetCombatState` |
| Fôlego (120, −2/s, 15 de dano/s) | `breath_ctrl` |
| Ressurreição (10% HP/MP, perda de EXP na cidade) | `Resurrect`, `PLAYER_SECONDLEVEL_CONFIG` |
| IA dos monstros, tempo de renascimento e passeio | `aggro_policy`, `ai_policy`, `npcgen.data`, `ai_rest_task` |
| Coleta: tempo `Rand(time_min, time_max)`, material por `RandSelect`, quantidade `num1`/`num2`, ferramenta gasta, reaparecimento | `mine_spawner::GenerateMineParam`, `gmatter_mine_imp`, `session_gather` |
| Espada voadora: tempo gasto só acelerando, recarga por pedra de elemento | `flysword_fly_filter`, `flysword_item::OnCharge` |
| Missões: entrega, sub-missões, contagem de monstros, conclusão e recompensas | `libtask.so` (biblioteca de missões do servidor, com símbolos e DWARF): `ATaskTempl::CheckDeliverTask`, `DeliverTask`, `CheckKillMonster`, `RecursiveAward`, `DeliverByAwardData`, `NotifyClient`, `OnClientNotify` |
| Ornamentos e adições dos equipamentos | `generate_decoration`, `generate_equipment_addon_buffer`, `InitAllAddon` (classe de cada adição → `server/data/addons126.json`, gerado por `tools/re/extract_addons126.py`), `EPSA_addon::Activate`, `property_policy` |

Valores em `server/data/rules126.json` (gerado por `tools/re/extract_rules126.py`), fórmulas em
`server/pwserver/rules126.py`; cada trecho do código traz a marca `[1.2.6: função]`.
No 1.2.6 o dano vem quase todo da arma e a defesa da armadura: equipe-se (`!item <id>`, lojas ou drops).

### Comandos de GM (digite no chat)

| Comando | Efeito |
|---|---|
| `!locais` | lista os IDs de locais (cidades/vilas) |
| `!ir <id>`, `!ir <x> <z>` ou `!ir <x> <y> <z>` | teletransporta (id de local, posição no terreno ou altura exata) |
| `!nivel <n>` | define o nível |
| `!sp <n>` | define os pontos de habilidade (元神/SP) |
| `!dinheiro <n>` | define o dinheiro |
| `!item <id> [qtd] [drop]` | cria um item na mochila (ex.: `!item 1797 5` = 5 poções 中金创药); com `drop` o equipamento vem como drop de monstro, com adições aleatórias |
| `!cura` | recupera HP/MP |
| `!pos` | mostra a posição atual |
| `!npc <nome>` | vai até o NPC mais próximo com esse nome (ex.: `!npc Banqueiro`) |
| `!armazem` | abre o armazém em qualquer lugar |
| `!trace` | liga/desliga o registro de todos os comandos que o cliente envia (depuração) |

### De onde vêm NPCs e monstros

O cliente 0.7.2 não tem as posições (o `npcgen.data` sempre foi arquivo do servidor). Elas foram
importadas **uma única vez, como referência**, de um servidor 1.2.6 (máquina virtual `classico.ova`,
que **não** faz parte deste repositório):

1. `tools/vmfs.py` lê o disco da VM (`.vmdk` + ext4) sem ligar a VM e copia
   `/PWServer/gamed/config/world/npcgen.data` para `tools/ref126/`.
2. `tools/import_npcgen.py` cruza os IDs com o `elements.data` da 0.7.2 (os IDs são os mesmos entre
   as versões; o que não existe em 2005 é ignorado), ajusta as alturas ao terreno da 0.7.2 e grava
   `server/data/spawns.json`, com o nome em português do 1.2.6 como referência (`name_pt`).

3. `tools/import_mines.py` faz o mesmo com a seção de recursos do `npcgen.data` (pontos de coleta) e grava
   `server/data/mines.json`: só os IDs que existem na lista `MINE_ESSENCE` da 0.7.2; o servidor sorteia a
   posição de cada minério dentro da área, com a altura do terreno da 0.7.2.

O servidor e o cliente só usam arquivos da 0.7.2 e as tabelas já geradas em `server/data/`; para jogar
não é preciso ter nada do 1.2.6.

## Estrutura

```
./
├─ IniciarJogo.bat            prepara o cliente, abre o servidor e o jogo
├─ IniciarServidor.bat        só o servidor (-v = registra cada pacote)
├─ RestaurarClienteOriginal.bat  desfaz as alterações no cliente
├─ requirements-tools.txt     dependências das ferramentas de engenharia reversa (opcional)
├─ server/                    servidor (Python 3, só biblioteca padrão)
│  ├─ pwserver/crypto.py        RC4 + compressor MPPC + derivação de chaves HMAC-MD5
│  ├─ pwserver/octets.py        serialização GNET (big-endian, CompactUINT)
│  ├─ pwserver/protocols.py     IDs e layouts de protocolo extraídos do cliente
│  ├─ pwserver/session.py       handshake, login e personagens
│  ├─ pwserver/world.py         comandos de jogo (S2C/C2S), combate, IA, itens, coleta...
│  ├─ pwserver/gamedata.py      leitura do elements.data da 0.7.2
│  ├─ pwserver/tasks.py         leitura do tasks.data da 0.7.2 (missões)
│  ├─ pwserver/quests.py        motor de missões
│  ├─ pwserver/rules126.py      fórmulas derivadas do servidor 1.2.6
│  ├─ pwserver/equipment.py     geração de armas, armaduras, ornamentos e adições
│  ├─ config.json               porta e ponto de nascimento padrão
│  ├─ data/*.json               tabelas derivadas (posições, regras, habilidades, água, minérios, adições)
│  └─ tests/fake_client.py      cliente de teste em script
├─ tools/
│  ├─ setup_client.py           prepara o cliente 0.7.2 para o servidor local
│  ├─ pck.py                    extrai e reempacota arquivos .pck do cliente
│  ├─ import_npcgen.py, import_mines.py, import_water.py   geram server/data a partir do 1.2.6
│  ├─ vmfs.py                   lê arquivos do disco da VM do servidor 1.2.6 sem ligá-la
│  ├─ re/                       scripts de engenharia reversa (RTTI, emulação, tabelas de protocolo, DWARF)
│  └─ uinput.py, screen.ps1, autologin.ps1   automação usada nos testes
└─ pw-2005/                   cliente do jogo (NÃO incluído; instale aqui a sua cópia)
```

As ferramentas de `tools/re` e os importadores precisam dos arquivos do 1.2.6 em `tools/ref126/` e das
bibliotecas de `requirements-tools.txt` (`python -m venv tools/venv` e `tools\venv\Scripts\pip install -r
requirements-tools.txt`). Eles **não** são necessários para jogar: as tabelas já geradas estão em `server/data/`.

## Alterações feitas no cliente

Feitas por `tools/setup_client.py` e desfeitas por `RestaurarClienteOriginal.bat` (os originais ficam ao lado):

- `element/dbserver.conf`: endereço `221.192.136.1` → `127.0.0.1` (original em `dbserver.conf.orig`).
- `element/configs.pck`: `configs\serverlist.txt` vem vazio no beta. Passa a conter
  `Servidor Local<TAB>29000:127.0.0.1` (original em `configs.pck.bak`). O formato é **porta:ip**.
- `element/userdata/SystemSettings.ini`: modo janela, 1024×768 (só se o arquivo ainda não existir).

## Descobertas da engenharia reversa

**Arquivos `.pck` (Angelica Engine v2.0.2).** O fim do arquivo traz as assinaturas `0xFDFDFEEE`
e `0xF00DBEEF`. O offset da tabela de arquivos está ofuscado com XOR `0xA8937462`. Cada entrada
da tabela tem dois tamanhos (XOR `0xA8937462` e `0xF1A43653`), seguidos dos 276 bytes da entrada
comprimidos com zlib. Os arquivos também vêm em zlib. Exemplos de uso:

```
tools\venv\Scripts\python tools\pck.py list    pw-2005\element\configs.pck
tools\venv\Scripts\python tools\pck.py extract pw-2005\element\interfaces.pck unpacked\interfaces
tools\venv\Scripts\python tools\pck.py replace pw-2005\element\configs.pck configs\serverlist.txt arquivo.txt
```

**Rede (framework GNET da Wanmei).** Cada pacote é `CompactUINT tipo + CompactUINT tamanho + dados`.

1. S→C `Challenge(0x01)` = `{Octets nonce, int version=0x702}`.
2. C→S `Response(0x02)` = `{Octets usuário, Octets HMAC_MD5(MD5(usuário+senha), nonce)}`.
   Nesta versão, Response é 2 e KeyExchange é 3, o contrário das versões posteriores.
3. S→C `KeyExchange(0x03)` = `{Octets nonce_s, byte}`. A partir daí, C→S é cifrado com
   `RC4(HMAC_MD5(usuário, response ‖ nonce_s))`.
4. C→S `KeyExchange` = `{nonce_c}`. A partir daí, S→C é comprimido com MPPC e cifrado com
   `RC4(HMAC_MD5(usuário, response ‖ nonce_c))`.
   As chaves dependem da resposta HMAC, e não do hash da senha. Por isso o servidor aceita qualquer senha.
5. Depois vêm `OnlineAnnounce(4)`, `RoleList(0x52)/_Re(0x53)`, `CreateRole(0x54)/_Re(0x55)`,
   `SelectRole(0x46)/_Re(0x47)` e `EnterWorld(0x48)`.
6. O jogo trafega em `GamedataSend(0x22)` = `{Octets [u16 cmd][struct little-endian]}`.

**Sequência para entrar no mundo:**

1. O servidor envia `SELF_INFO_1 (0x08)`.
2. O cliente pede `GET_ALL_DATA (C2S 0x27)`.
3. O servidor responde com `SELF_INFO_00 (0x26)`, `SELF_GET_PROPERTY (0x32)`, inventários (`0x2B`),
   dinheiro (`0x52`) e `TASK_DATA (0x69)`.
4. `TASK_DATA` faz o cliente enviar `GetUIConfig`. O `GetUIConfig_Re` fecha a tela
   "正在进入完美世界……请稍候" (Entrando no Perfect World… aguarde).

As tabelas completas estão em `tools/re`: `s2c_table.txt` (211 comandos S2C com tamanhos),
`c2s_table.txt` e `host_msgs.txt`.

A criptografia (RC4 e MPPC) foi validada executando as classes de segurança do próprio cliente no
emulador Unicorn (`tools/re/test_crypto.py`, `test_mppc.py`).

## Desinstalar

Rode `RestaurarClienteOriginal.bat` e apague a pasta do repositório. Nada é instalado fora dela.

## Fontes sobre o jogo

- [Perfect World (video game) — Wikipedia](https://en.wikipedia.org/wiki/Perfect_World_(video_game))
- [Perfect World Games (empresa) — Wikipedia](https://en.wikipedia.org/wiki/Perfect_World_Games)
- [17173 — 网游厂商编年史:完美世界八年历程回顾](https://news.17173.com/content/2012-11-05/20121105100638325_1.shtml)
