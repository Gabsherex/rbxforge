# rbxforge — criador de jogos Roblox para IAs

JSON declarativo → arquivo `.rbxlx` (abre direto no Roblox Studio). Só Python 3, sem dependências.

Fluxo da IA: `python3 rbxforge.py schema` (ler a spec) → `init game.json` → editar → `check game.json` (corrigir todo ERR/WARN) → `build game.json` → abrir o `.rbxlx` no Studio.

- Comportamentos prontos sem escrever Luau: `kill`, `checkpoint`, `coin`, `goal`, `bounce`, `mover`, `spinner` (geram o script `RbxforgeRuntime`, com leaderstats Coins/Wins).
- `repeat` duplica peças; `path` marca a rota e o `check` avisa saltos impossíveis (vão > 8 studs, subida > 6).
- Scripts próprios em Luau via `scripts` (`source` ou `file`).
- Erros dizem o caminho do campo e a correção.

Limites: gera mapas de peças + scripts (sem terreno, modelos importados nem GUI visual); não foi aberto no Studio aqui, só validado como XML.
