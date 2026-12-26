# Perfect World (完美世界) 0.7.2 BETA — a local server study

> **Notice.** This repository is a non-commercial reverse-engineering **study** of an **old** version of the
> game: the 2005 Chinese public beta (client 0.7.2, build 1137). It is not affiliated with, authorized or
> endorsed by the owners of the game, and there is no commercial intent of any kind.
>
> *Perfect World* (完美世界) was developed and published by **Beijing Perfect World**
> (北京完美时空网络技术有限公司, now Perfect World Co., Ltd.); its public beta was launched in November 2005.
> All rights to the game, its names, images, models, texts and client and server files belong to them.
> **No game files are included in this repository**: it only contains the server code written for this study,
> tools, derived data tables and documentation.
>
> **About version 1.2.6.** The 0.7.2 client does not contain the server side of the game (rules, positions,
> quests...). Everything that was missing was **approximated** using a 1.2.6 client and server as a reference
> (data layouts, formulas and missing values). Files, models and animations are still the 0.7.2 ones; code that
> came from 1.2.6 is tagged `[1.2.6: function]`. Details in
> [Game rules derived from 1.2.6](#game-rules-derived-from-126).

## Requirements

- **Windows** (the 2005 client is a 32-bit Windows executable; tested on Windows 11).
- **Python 3.10 or newer** on the PATH (`py` or `python`). The server only uses the standard library:
  nothing to install with `pip`.
- **The 0.7.2 build 1137 public beta client**: the archive `完美世界公测客户端.zip` or the three CD folders
  `PW_DISK1`, `PW_DISK2`, `PW_DISK3`. A copy of the archive
  is available through [Google Drive (download the ZIP)](https://drive.google.com/file/d/1FxkhdD93X7wQbbEgwUC-Slxqo_dqaJ_c/view)
  (also see the [Google Drive folder](https://drive.google.com/drive/folders/1Ah94PJNWK1liorXksSdI0zTOjS6KStfF)).
  Every installed file can be checked against [`tools/client_0.7.2_build1137.sha256`](tools/client_0.7.2_build1137.sha256),
  which contains the SHA-256 hashes of the 1,232 original files installed from the CDs
  (`elementclient.exe` = `619163f5adda30c98ecb4b3eebf1bf3d44c4b7b0c618007a0d3b14d4cfe1cdc1`).

## How to run

1. Clone the repository:
   ```
   git clone https://github.com/Guilherme-Luis/Perfect-World-0.7.2-BETA.git
   ```
2. Download **`完美世界公测客户端.zip`** from the [Google Drive link](https://drive.google.com/file/d/1FxkhdD93X7wQbbEgwUC-Slxqo_dqaJ_c/view)
   and place it in the repository folder. Alternatively, place the three extracted CD folders
   **`PW_DISK1`**, **`PW_DISK2`** and **`PW_DISK3`** there. The ZIP must contain `PW_DISK1/data1.cab`.
3. Double-click **`IniciarInstalador.bat`** (step 1 of 2, "installer"). It:
   - installs the client into `pw-2005` directly from the ZIP or CD folders, without running the 2005 installer
     and without extracting the ZIP first (`tools/install_client.py`). It typically takes about **40 seconds**,
     and only happens the first time;
   - verifies all 1,232 installed files against the SHA-256 list in
     [`tools/client_0.7.2_build1137.sha256`](tools/client_0.7.2_build1137.sha256) (on later runs it only
     verifies them);
   - prepares the client for the local server and configures **windowed mode at 1024×768**
     (`tools/setup_client.py`, see [Changes made to the client](#changes-made-to-the-client)).
4. Double-click **`IniciarServidor.bat`** (step 2 of 2, "server"). It starts the server in its window (port
   **29000**) and opens the game as soon as the server is ready. Keep that window open while playing. If the
   server is already running, it only opens the game; if the game is already open, it does nothing.
5. On the beta notice click **确定** (OK). The server "Local" is already selected.
6. Type any user name and password and click **进入游戏** (enter game): the account is created on the spot (the
   server accepts any password). Create a character with **创建角色**, type a name, **确定**, then **进入游戏**.

The client is started as `elementclient.exe game:pw`, the argument its original launcher passes; started without
it, the game only says "请运行Launcher来启动游戏" (please start the game from the Launcher). The executable itself
is not modified.

`IniciarServidor.bat -v` logs every packet. Accounts, characters,
positions and interface settings are stored in `server/data/pw.db` (SQLite, created on the first run).

New characters start at their race's birth point, read from the class table (`clsconfig`) of the 1.2.6 server
database: humans near 剑仙城 (鹏程客栈), untamed at 北关营地 (应龙谷) and winged elves at 落缨村 (羽嘉森林);
the heights match the 0.7.2 terrain exactly.

## What works

| Feature | Status |
|---|---|
| Server list, login and encryption | ok |
| List, create, delete and select characters | ok |
| Enter the world, HUD (HP/MP/level/attributes) and minimap | ok |
| Walking, with the position saved on logout | ok |
| Public chat, interface and help settings | ok |
| NPCs and monsters at their original positions (1,479 NPCs, 25,995 monsters) | ok |
| Talking to NPCs (opens the dialog window) | ok |
| Melee combat (with swing animation), AI (wander, chase, attack), aggressive monsters, EXP, levels, monster respawn | ok |
| Monster AI with the 1.2.6 server rules: sight (`sight_range`), forgetting the target after `aggro_time` without being hit, giving up beyond `aggro_range`, returning home at 100 m, calling their own faction for help — 0.7.2 values | ok |
| Monsters move according to where they live (`MONSTER_ESSENCE` +0x344: 0 ground, 1 water, 2 air): ground ones walk on the ground, water ones stay in the client's own water areas (`maps/world/bsdata`, 103 areas; shore spawns moved to the nearest water), flyers keep flying | ok |
| Player death and resurrection ("回到附近城市" goes to the nearest town/village; the scroll revives in place) | ok |
| Water: the camera dives, breath bar, drowning (water areas imported from the 1.2.6 `watermap` → `server/data/water.json`) | ok |
| Teleport through NPCs | server ready (service 5); the client's destination screen does not list the cities yet — use `!ir` |
| Inventory saved in the database, item and money drops from monsters (real drop tables); loot falls on the ground next to the corpse, reserved for 30 s to the killer (1.2.6 rule) | ok |
| Potions (instant/gradual healing), 回城香 (return to town), resurrection scroll | ok |
| Buying/selling at NPCs (real prices from `elements.data`) | implemented, not tested in game yet |
| Storage (banker → 普通存储服务, or `!armazem`): store/withdraw items and money, saved in the database | ok |
| Mail (banker → 邮件服务): opens the (empty) inbox; writing/reading letters not yet | partial |
| NPC services not implemented yet (auction, crafting...) | the server says so in chat and reopens the NPC window; close it to release the character |
| Learning skills from the class master (real SP/money/level costs extracted from `elementskill.dll` → `server/data/skills.json`), saved in the database | ok |
| Using skills: animation, MP, preparation time, cooldown and damage (values from the `elementskill.dll` descriptions) | ok — damage skills; buffs/heals/effects only play the animation for now |
| Shortcut bar (F1–F8) | saved when leaving through the game menu (退出游戏) |
| Weapons and armor: attributes generated as in 1.2.6 (`generate_weapon`/`generate_armor`, 0.7.2 values), equip/unequip (right click), requirements, effect on attributes, appearance, drops, buying | ok |
| Spending attribute points (character window, 确定) | ok |
| Dropping items on the ground (from the bag or equipped) and picking them up again; items stay 300 s on the ground, 30 s reserved to the owner (1.2.6 rules) | ok |
| "E" panel: meditate (×2 regeneration as in 1.2.6), 29 emotes, flying with a flying sword/wings (slot 12; wings cost MP per second), picking up items | ok |
| Speed flying ("E" panel): flying swords only; adds the rush speed and spends the sword's time (in 1.2.6 the time is only spent while rushing) | ok |
| Recharging the flying sword: drag element stones (一元石…完美石) onto the equipped sword; each stone adds `time_per_element` up to the maximum | ok |
| Gathering (ore, wood, herbs, chests): 4,427 points at the 1.2.6 positions, only the types that exist in 0.7.2; needs the point's tool (矿铲, sold by the 货郎 merchants; chests need their key, which is used up); time, materials, quantity, EXP/SP and respawn follow the 1.2.6 rules | ok |
| "E" panel: party, trade and personal shop (need other players) | not implemented |
| Ornaments (necklace, rings, pendant...): attributes generated as in 1.2.6 (`generate_decoration`), equipped in the right slots (two rings), damage/magic/defense/evasion/resistances added to the character | ok |
| Random addons (附加属性) on weapons, armor and ornaments dropped by monsters: count and roll as in 1.2.6, 0.7.2 values; addons that change the item itself (defense, damage, resistances, durability, speed) and those that change character attributes (HP, MP, strength, agility, accuracy, evasion, resistances, speed, critical...) already take effect | ok |
| Quests: accept at the NPC (service 7), automatic quests, steps in order/random, killing monsters (counter), collecting items, talking to NPCs and handing in (service 8), rewards (EXP, SP, money, items, follow-up quest), giving up, list saved in the database — 0.7.2 `tasks.data` data, 1.2.6 `libtask.so` rules | ok (first version) |
| Quests: time limits, party quests, scaled rewards, quest items handed out by NPCs (service 6) | not implemented |
| Durability wear, other players | not implemented |

### Game rules derived from 1.2.6

The 0.7.2 client contains the configuration values (classes, level adjustment, EXP table, ores), but not the
server formulas. The formulas were read from the 1.2.6 server (the `gs` binary, with symbols) and applied to the
**0.7.2 data**. Only the values that 0.7.2 lacks come from 1.2.6 (base attributes from `ptemplate.conf` and the
EXP loss from `PLAYER_SECONDLEVEL_CONFIG`):

| Rule | 1.2.6 source |
|---|---|
| Attributes per class and level (HP, MP, damage, defense, evasion, accuracy, regeneration, speed) | `ptemplate.conf` + `CHARRACTER_CLASS_CONFIG`, `property_policy`, `player_template::__LevelUp` |
| EXP table, attribute points (5/level) | `PLAYER_LEVELEXP_CONFIG`, `GetStatusPointPerLevel` |
| Hit/miss, defense reduction, minimum damage 1 | `AttackJudgement`, `GetDamageReduce`, `DoDamage` |
| EXP/SP/money/items according to the level difference | `PARAM_ADJUST_CONFIG`, `ReceiveExp`, `DropItemFromData` |
| Regeneration (per second, ×4 out of combat), 15 s combat state | `GenHPandMP`, `SetCombatState` |
| Breath (120, −2/s, 15 damage/s) | `breath_ctrl` |
| Resurrection (10% HP/MP, EXP loss in town) | `Resurrect`, `PLAYER_SECONDLEVEL_CONFIG` |
| Monster AI, respawn time and wandering | `aggro_policy`, `ai_policy`, `npcgen.data`, `ai_rest_task` |
| Gathering: time `Rand(time_min, time_max)`, material by `RandSelect`, quantity `num1`/`num2`, tool used up, respawn | `mine_spawner::GenerateMineParam`, `gmatter_mine_imp`, `session_gather` |
| Flying sword: time spent only while rushing, recharge with element stones | `flysword_fly_filter`, `flysword_item::OnCharge` |
| Quests: delivery, sub-quests, monster counting, completion and rewards | `libtask.so` (the server quest library, with symbols and DWARF): `ATaskTempl::CheckDeliverTask`, `DeliverTask`, `CheckKillMonster`, `RecursiveAward`, `DeliverByAwardData`, `NotifyClient`, `OnClientNotify` |
| Ornaments and equipment addons | `generate_decoration`, `generate_equipment_addon_buffer`, `InitAllAddon` (handler class of each addon → `server/data/addons126.json`, generated by `tools/re/extract_addons126.py`), `EPSA_addon::Activate`, `property_policy` |

Values are in `server/data/rules126.json` (generated by `tools/re/extract_rules126.py`), formulas in
`server/pwserver/rules126.py`; every piece of code carries the `[1.2.6: function]` tag.
In 1.2.6 damage comes almost entirely from the weapon and defense from the armor: gear up (`!item <id>`,
shops or drops).

### GM commands (type them in chat)

The command names are Portuguese.

| Command | Effect |
|---|---|
| `!locais` | lists the location IDs (cities/villages) |
| `!ir <id>`, `!ir <x> <z>` or `!ir <x> <y> <z>` | teleports (location id, position on the terrain or exact height) |
| `!nivel <n>` | sets the level |
| `!sp <n>` | sets the skill points (元神/SP) |
| `!dinheiro <n>` | sets the money |
| `!item <id> [count] [drop]` | creates an item in the bag (e.g. `!item 1797 5` = 5 中金创药 potions); with `drop`, equipment is generated as a monster drop, with random addons |
| `!cura` | restores HP/MP |
| `!pos` | shows the current position |
| `!npc <name>` | goes to the nearest NPC with that name (e.g. `!npc Banqueiro`) |
| `!armazem` | opens the storage anywhere |
| `!trace` | toggles logging of every command the client sends (debugging) |

### Where NPCs and monsters come from

The 0.7.2 client does not contain the positions (`npcgen.data` has always been a server file). They were
imported **once, as a reference**, from a 1.2.6 server (the `classico.ova` virtual machine, which is **not** part
of this repository):

1. `tools/vmfs.py` reads the VM disk (`.vmdk` + ext4) without starting the VM and copies
   `/PWServer/gamed/config/world/npcgen.data` to `tools/ref126/`.
2. `tools/import_npcgen.py` matches the IDs with the 0.7.2 `elements.data` (IDs are the same across versions;
   whatever did not exist in 2005 is skipped), fits the heights to the 0.7.2 terrain and writes
   `server/data/spawns.json`, with the 1.2.6 Portuguese name as a reference (`name_pt`).
3. `tools/import_mines.py` does the same with the resource section of `npcgen.data` (gathering points) and writes
   `server/data/mines.json`: only the IDs present in the 0.7.2 `MINE_ESSENCE` list; the server places each ore at
   a random spot inside its area, at the 0.7.2 terrain height.

The server and the client only use 0.7.2 files and the tables already generated in `server/data/`; nothing from
1.2.6 is needed to play.

## Layout

```
./
├─ IniciarInstalador.bat      step 1: installs, verifies and prepares the client
├─ IniciarServidor.bat        step 2: starts the server and opens the game (-v = log every packet)
├─ RestaurarClienteOriginal.bat  undoes the changes made to the client
├─ requirements-tools.txt     dependencies of the reverse-engineering tools (optional)
├─ server/                    server (Python 3, standard library only)
│  ├─ pwserver/crypto.py        RC4 + MPPC compressor + HMAC-MD5 key derivation
│  ├─ pwserver/octets.py        GNET serialization (big-endian, CompactUINT)
│  ├─ pwserver/protocols.py     protocol IDs and layouts extracted from the client
│  ├─ pwserver/session.py       handshake, login and characters
│  ├─ pwserver/world.py         game commands (S2C/C2S), combat, AI, items, gathering...
│  ├─ pwserver/gamedata.py      reader for the 0.7.2 elements.data
│  ├─ pwserver/tasks.py         reader for the 0.7.2 tasks.data (quests)
│  ├─ pwserver/quests.py        quest engine
│  ├─ pwserver/rules126.py      formulas derived from the 1.2.6 server
│  ├─ pwserver/equipment.py     generation of weapons, armor, ornaments and addons
│  ├─ config.json               port and default birth point
│  ├─ data/*.json               derived tables (positions, rules, skills, water, ores, addons)
│  └─ tests/fake_client.py      scripted test client
├─ tools/
│  ├─ abrir_jogo.bat            opens the game once the server listens (used by IniciarServidor.bat)
│  ├─ install_client.py         installs the client from its zip/CDs (and --verify checks an installed one)
│  ├─ client_0.7.2_build1137.sha256   SHA-256 of every file of the original client
│  ├─ setup_client.py           prepares the 0.7.2 client for the local server
│  ├─ pck.py                    extracts and repacks the client's .pck archives
│  ├─ import_npcgen.py, import_mines.py, import_water.py   build server/data from 1.2.6
│  ├─ vmfs.py                   reads files from the 1.2.6 server VM disk without starting it
│  ├─ re/                       reverse-engineering scripts (RTTI, emulation, protocol tables, DWARF)
│  └─ uinput.py, screen.ps1, autologin.ps1   automation used for testing
└─ pw-2005/                   game client (NOT included; install your own copy here)
```

The `tools/re` scripts and the importers need the 1.2.6 files in `tools/ref126/` and the libraries in
`requirements-tools.txt` (`python -m venv tools/venv` and `tools\venv\Scripts\pip install -r
requirements-tools.txt`). They are **not** needed to play: the generated tables are already in `server/data/`.

## Changes made to the client

Applied by `tools/setup_client.py` and undone by `RestaurarClienteOriginal.bat` (the originals are kept next to
the files):

- `element/dbserver.conf`: address `221.192.136.1` → `127.0.0.1` (original in `dbserver.conf.orig`).
- `element/configs.pck`: `configs\serverlist.txt` is empty in the beta. It now contains
  `Local<TAB>29000:127.0.0.1` (original in `configs.pck.bak`). The format is **port:ip**. The name must stay
  short (about 9 characters at most): the server selection window builds each row with
  `swprintf(wchar_t buf[20], L"%s\t%s\t???", name, ping)`, and a longer name overflows that buffer and crashes
  the client as soon as the list is opened.
- `element/userdata/SystemSettings.ini`: window mode, 1024×768 (only if the file does not exist yet).
- `element/userdata/currentserver.ini`: "Local" already selected (written when the file does not exist yet, or
  when it still names "Servidor Local", the old name that caused the crash above).

To check that an installed client still matches the CDs: `py -3 tools\install_client.py --verify`.

## Reverse-engineering findings

**Client installer (`data1.cab` + `data2.cab` + `data3.cab`).** The three files form one continuous stream of
entries compressed in zlib blocks. The stream starts with a 32-byte header (`u32` entry count, `u64` total size,
`u32` number of cabs...), followed by entries in the form
`{wchar name[256], u32 type (0 folder, 1 file), u32 blocks}`. File contents are stored in blocks containing
`{u32 compressed size, u32 original size (51,200), zlib data}`. `tools/install_client.py` decodes this format
directly from the ZIP, so there is no need to extract the archive or run the original 2005 installer.

**`.pck` archives (Angelica Engine v2.0.2).** The end of the file holds the signatures `0xFDFDFEEE` and
`0xF00DBEEF`. The file table offset is obfuscated with XOR `0xA8937462`. Each table entry has two sizes (XOR
`0xA8937462` and `0xF1A43653`), followed by the 276-byte entry compressed with zlib. The files themselves are
zlib-compressed too. Examples:

```
tools\venv\Scripts\python tools\pck.py list    pw-2005\element\configs.pck
tools\venv\Scripts\python tools\pck.py extract pw-2005\element\interfaces.pck unpacked\interfaces
tools\venv\Scripts\python tools\pck.py replace pw-2005\element\configs.pck configs\serverlist.txt file.txt
```

**Network (Wanmei's GNET framework).** Every packet is `CompactUINT type + CompactUINT size + data`.

1. S→C `Challenge(0x01)` = `{Octets nonce, int version=0x702}`.
2. C→S `Response(0x02)` = `{Octets user, Octets HMAC_MD5(MD5(user+password), nonce)}`.
   In this version Response is 2 and KeyExchange is 3, the opposite of later versions.
3. S→C `KeyExchange(0x03)` = `{Octets nonce_s, byte}`. From then on C→S is encrypted with
   `RC4(HMAC_MD5(user, response ‖ nonce_s))`.
4. C→S `KeyExchange` = `{nonce_c}`. From then on S→C is MPPC-compressed and encrypted with
   `RC4(HMAC_MD5(user, response ‖ nonce_c))`.
   The keys depend on the HMAC response, not on the password hash. That is why the server accepts any password.
5. Then come `OnlineAnnounce(4)`, `RoleList(0x52)/_Re(0x53)`, `CreateRole(0x54)/_Re(0x55)`,
   `SelectRole(0x46)/_Re(0x47)` and `EnterWorld(0x48)`.
6. The game runs over `GamedataSend(0x22)` = `{Octets [u16 cmd][little-endian struct]}`.

**Entering the world:**

1. The server sends `SELF_INFO_1 (0x08)`.
2. The client asks for `GET_ALL_DATA (C2S 0x27)`.
3. The server answers with `SELF_INFO_00 (0x26)`, `SELF_GET_PROPERTY (0x32)`, inventories (`0x2B`),
   money (`0x52`) and `TASK_DATA (0x69)`.
4. `TASK_DATA` makes the client send `GetUIConfig`. `GetUIConfig_Re` closes the
   "正在进入完美世界……请稍候" screen (Entering Perfect World… please wait).

The full tables are in `tools/re`: `s2c_table.txt` (211 S2C commands with sizes), `c2s_table.txt` and
`host_msgs.txt`.

The cryptography (RC4 and MPPC) was validated by running the client's own security classes in the Unicorn
emulator (`tools/re/test_crypto.py`, `test_mppc.py`).

## Uninstall

Run `RestaurarClienteOriginal.bat` and delete the repository folder. Nothing is installed outside it.

## Sources about the game

- [Perfect World (video game) — Wikipedia](https://en.wikipedia.org/wiki/Perfect_World_(video_game))
- [Perfect World Games (company) — Wikipedia](https://en.wikipedia.org/wiki/Perfect_World_Games)
- [17173 — 网游厂商编年史:完美世界八年历程回顾](https://news.17173.com/content/2012-11-05/20121105100638325_1.shtml)
