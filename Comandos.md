# Comandos do servidor local

Comandos que o servidor local entende. Para usar, abra o chat dentro do jogo (Enter), digite o comando
começando com `!` e envie. Mensagens que começam com `!` não vão para o chat público: o servidor as executa
e, quando há resposta, ela aparece no chat como `[Servidor] ...`.

Qualquer personagem pode usar todos os comandos: o servidor é local e não tem contas de GM.

> O cliente de 2005 não mostra acentos latinos no chat (aparece `□`). Digite os comandos sem acento:
> `!armazem`, `!nivel`, `!dinheiro`.

## Resumo

| Comando | Outros nomes | O que faz |
|---|---|---|
| `!ir <id>` | `!tp`, `!go` | Teleporta para uma cidade ou vila da [tabela de locais](#teleporte-para-cidades-e-vilas) |
| `!ir <x> <z>` | `!tp`, `!go` | Teleporta para uma posição do mapa, na altura do terreno (na água, chega boiando) |
| `!ir <x> <y> <z>` | `!tp`, `!go` | Teleporta para uma posição exata, com a altura informada |
| `!locais` | | Mostra no chat todos os IDs de locais e seus nomes |
| `!npc <nome>` | | Vai até o NPC mais próximo cujo nome contém o texto (ex.: `!npc Banqueiro`) |
| `!pos` | `!onde` | Mostra a sua posição atual (`x`, `y`, `z`) |
| `!nivel <n>` | `!level` | Define o nível (1 a 150), zera a EXP e enche HP e MP |
| `!sp <n>` | | Define os pontos de habilidade (元神 / SP) |
| `!dinheiro <n>` | `!money` | Define o dinheiro |
| `!item <id> [qtd]` | | Cria um item na bolsa (ex.: `!item 1797 5`) |
| `!item <id> [qtd] drop` | `d` no lugar de `drop` | Cria o equipamento como se tivesse caído de um monstro, com atributos adicionais aleatórios |
| `!cura` | `!heal` | Enche HP e MP |
| `!armazem` | `!banco` | Abre o armazém em qualquer lugar |
| `!trace` | | Liga/desliga o registro, no log do servidor, de tudo o que o cliente envia (depuração) |

Um comando desconhecido mostra a lista resumida no chat. Parâmetros errados respondem
`parametros invalidos`.

## Teleporte para cidades e vilas

Use `!ir <id>`. Os IDs e as posições vêm do próprio cliente 0.7.2 (`maps/world/world_targets.txt`); são os
mesmos destinos usados pelos NPCs teleportadores.

Na coluna "Nome em português", os nomes **sem asterisco** são os da versão brasileira (tirados dos NPCs do
1.2.6, por exemplo 万流城长老 = "Ancião da Cidade Universal"). Os nomes com `*` são traduções livres do
chinês.

### Grandes cidades

| Comando | Cidade | Nome em português |
|---|---|---|
| `!ir 3801` | 祖龙城北 | Cidade dos Dragões, portão norte |
| `!ir 3802` | 祖龙城西 | Cidade dos Dragões, portão oeste |
| `!ir 3803` | 祖龙城南 | Cidade dos Dragões, portão sul (ponto de entrada padrão do servidor) |
| `!ir 2101` | 剑仙城 | Cidade dos Imortais da Espada\* (cidade dos humanos) |
| `!ir 5201` | 积羽城 | Cidade das Plumas\* (cidade dos elfos alados) |
| `!ir 1801` | 万流城 | Cidade Universal |
| `!ir 3501` | 万化城 | Cidade das Mil Transformações\* |
| `!ir 1501` | 万劫城 | Cidade da Perdição |
| `!ir 6301` | 寻梦港 | Porto dos Sonhos |

### Pontos de nascimento das raças

Não estão na lista de locais; use as coordenadas:

| Comando | Local | Raça |
|---|---|---|
| `!ir 217.3 218.52 2838.37` | 鹏程客栈, perto de 剑仙城 | Humanos |
| `!ir -1442 242.16 1383.11` | 北关营地, 应龙谷 | Bárbaros (妖族) |
| `!ir -317.43 218.09 -910.99` | 落缨村, 羽嘉森林 | Elfos alados (羽族) |

### Todos os locais

Ordenados de norte a sul (do topo do mapa para baixo).

| Comando | Local | Nome em português |
|---|---|---|
| `!ir 1001` | 雪霏村 | Vila Nevada |
| `!ir 1101` | 碎冰村 | Vila do Gelo Partido\* |
| `!ir 1201` | 雪崩村 | Vila da Avalanche\* |
| `!ir 1301` | 伐木场 | Madeireira\* |
| `!ir 1501` | 万劫城 | Cidade da Perdição |
| `!ir 1801` | 万流城 | Cidade Universal |
| `!ir 1802` | 北屏镇 | Vila da Barreira Norte\* |
| `!ir 1803` | 东屏镇 | Vila da Barreira Leste\* |
| `!ir 1804` | 南屏镇 | Vila da Barreira Sul\* |
| `!ir 1901` | 远征营地 | Acampamento da Expedição\* |
| `!ir 2001` | 苏木尔营 | Campo de Su Muer |
| `!ir 2101` | 剑仙城 | Cidade dos Imortais da Espada\* |
| `!ir 2103` | 侠隐村 | Vila do Herói Oculto\* |
| `!ir 2201` | 四方寨 | Fortim dos Quatro Cantos\* |
| `!ir 2301` | 渔村 | Vila dos Pescadores\* |
| `!ir 2601` | 沐火村 | Vila do Fogo |
| `!ir 2701` | 胡姬村 | Vila das Dançarinas\* |
| `!ir 2801` | 疾风部落 | Tribo dos Ventos |
| `!ir 2901` | 信风镇 | Vila dos Ventos Alísios\* |
| `!ir 3101` | 联军营地 | Acampamento da Aliança\* |
| `!ir 3401` | 飞来镇 | Vila Feilai\* |
| `!ir 3501` | 万化城 | Cidade das Mil Transformações\* |
| `!ir 3701` | 邻水镇 | Vila Beira-Rio\* |
| `!ir 3801` | 祖龙城北 | Cidade dos Dragões, portão norte |
| `!ir 3802` | 祖龙城西 | Cidade dos Dragões, portão oeste |
| `!ir 3803` | 祖龙城南 | Cidade dos Dragões, portão sul |
| `!ir 3901` | 无为村 | Vila Wuwei\* |
| `!ir 4201` | 落日镇 | Cidade do Pôr-do-sol |
| `!ir 4301` | 断桥村 | Vila da Ponte Quebrada\* |
| `!ir 4401` | 古风口 | Passo do Vento Antigo\* |
| `!ir 4502` | 镜湖居 | Morada do Lago Espelhado\* |
| `!ir 4601` | 幽兰村 | Vila da Orquídea\* |
| `!ir 4701` | 桃源镇 | Vila dos Pessegueiros\* |
| `!ir 5001` | 鸣沙村 | Vila da Areia |
| `!ir 5101` | 野人村 | Vila dos Selvagens\* |
| `!ir 5201` | 积羽城 | Cidade das Plumas\* |
| `!ir 5302` | 踏箭山庄 | Vila das Flechas |
| `!ir 5401` | 砥石寨 | Fortim da Pedra de Amolar\* |
| `!ir 5501` | 迷失村 | Vila Perdida\* |
| `!ir 5801` | 夜郎村 | Vila Yelang |
| `!ir 5901` | 南柯寨 | Vila Nanke |
| `!ir 6001` | 倚竹村 | Vila do Bambu |
| `!ir 6101` | 獠牙镇 | Cidade da Presa |
| `!ir 6201` | 云梦村 | Vila Yunmeng\* |
| `!ir 6301` | 寻梦港 | Porto dos Sonhos |

### Coordenadas do mapa do jogo

`!ir <x> <z>` usa as coordenadas do mundo, que não são os números mostrados no minimapa. Para converter as
coordenadas do minimapa (`mapa_x`, `mapa_y`):

```
x = (mapa_x - 400) × 10
z = (mapa_y - 550) × 10
```

Exemplo: o minimapa mostra `421, 834` → `!ir 210 2840`. O comando `!pos` mostra a posição em coordenadas
do mundo, que podem ser usadas direto no `!ir`.

## Ir até um NPC

`!npc <texto>` procura, entre todos os NPCs, os que têm o texto no nome (em português ou em chinês) e leva
você ao mais próximo. Não use acentos; um pedaço do nome basta.

| Comando | NPC |
|---|---|
| `!npc Banqueiro` | Banqueiro (armazém e correio) |
| `!npc Botic` | Boticário (poções) |
| `!npc Ferreiro` | Ferreiro (armas) |
| `!npc Alfaiate` | Alfaiate (armaduras) |
| `!npc Joalheiro` | Joalheiro (仙石收集商) |
| `!npc Comerciante` | Comerciante (货郎; vende o 矿铲 para coleta) |
| `!npc Teleport` | Teleportador(a); a tela de destinos do cliente ainda não lista as cidades, use `!ir` |
| `!npc Alquimista` | Alquimista |
| `!npc Guerreiro Mestre` | Mestre dos guerreiros (aprender habilidades) |
| `!npc Maga Mestre` | Mestra dos magos |
| `!npc rbaro Mestre` | Mestre dos bárbaros (o nome é "Bárbaro Mestre ...", e o acento não pode ser digitado: basta o pedaço sem acento) |
| `!npc Sacerdotisa` | Mestra das sacerdotisas |
| `!npc Arqueiro` | Mestre dos arqueiros |
| `!npc Feiticeira` | Mestra das feiticeiras |
| `!npc Mestre de V` | Mestre de voo (o nome é "Mestre de Vôo", com acento) |

## Itens úteis

Use `!item <id> [quantidade]`. Os IDs são os do `elements.data` do cliente 0.7.2.

| Comando | Item |
|---|---|
| `!item 1796 10` | 小金创药: poção de HP pequena |
| `!item 1797 10` | 中金创药: poção de HP média (nível 5) |
| `!item 1798 10` | 大金创药: poção de HP grande (nível 15) |
| `!item 1804 10` | 小神气丸: poção de MP pequena |
| `!item 1805 10` | 中神气丸: poção de MP média (nível 5) |
| `!item 1806 10` | 大神气丸: poção de MP grande (nível 15) |
| `!item 2100 5` | 回城香: volta para a cidade |
| `!item 3043 5` | 复活卷轴: pergaminho de ressurreição (revive no lugar) |
| `!item 3073` | 矿铲: ferramenta para coletar minério |
| `!item 2680` | 飞仙剑: espada voadora (equipe e use voar no painel "E") |
| `!item 2096` | 羽人翅膀: asas dos elfos alados (gastam MP por segundo) |
| `!item 5630 10` | 一元石: pedra elemental para recarregar a espada voadora (arraste sobre ela) |
| `!item 5639` | 完美石: a pedra elemental mais forte |

Para gerar equipamentos com atributos adicionais aleatórios, como os que caem de monstros, acrescente
`drop` no final: `!item <id> 1 drop`.

## Comandos pelo lado do servidor

Sem entrar no jogo:

- **`IniciarServidor.bat -v`**: abre o servidor registrando cada pacote no log (`server/logs/server.log`).
- **`server/data/admin.txt`**: escreva linhas no formato `<nome do personagem> !<comando>` (ex.:
  `teste !ir 3803`). Em até 1 segundo o servidor executa cada linha como se o personagem tivesse digitado
  o comando e apaga o arquivo. Serve para ajudar um personagem travado sem reiniciar o servidor. O
  personagem precisa estar no jogo.
