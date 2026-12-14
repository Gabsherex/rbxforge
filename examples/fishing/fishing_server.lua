local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local Msg = Instance.new("RemoteEvent"); Msg.Name = "Msg"; Msg.Parent = RS

local RODS = {
	{name = "Vara de Galho", price = 0, luck = 1, cd = 3},
	{name = "Vara de Bambu", price = 100, luck = 1.5, cd = 2.5},
	{name = "Vara de Fibra", price = 500, luck = 2.2, cd = 2},
	{name = "Vara de Carbono", price = 2500, luck = 3.5, cd = 1.5},
	{name = "Vara Dourada", price = 12000, luck = 6, cd = 1},
}
local FISH = {
	{name = "Sardinha", value = 5, w = 60}, {name = "Tilápia", value = 12, w = 30},
	{name = "Truta", value = 30, w = 15}, {name = "Atum", value = 80, w = 6},
	{name = "Peixe-espada", value = 250, w = 2}, {name = "Tubarão", value = 1000, w = 0.5},
}
local BAG_BASE, BAG_STEP, BAG_MAX = 5, 5, 10
local function bagPrice(lv) return 50 * 2 ^ lv end
local function cap(s) return BAG_BASE + BAG_STEP * s.bagLv end
local state = {}

local function say(p, t) Msg:FireClient(p, t) end

local function refresh(p)
	local s, ls = state[p], p:FindFirstChild("leaderstats")
	if not (s and ls) then return end
	ls.Dinheiro.Value = s.money
	ls.Vara.Value = RODS[s.rod].name
	ls.Mochila.Value = #s.bag .. "/" .. cap(s)
	local nr = RODS[s.rod + 1]
	ls.ProxVara.Value = nr and ("$" .. nr.price) or "MAX"
	ls.ProxMochila.Value = s.bagLv < BAG_MAX and ("$" .. bagPrice(s.bagLv)) or "MAX"
end

Players.PlayerAdded:Connect(function(p)
	state[p] = {money = 0, rod = 1, bagLv = 0, bag = {}, busy = false}
	local ls = Instance.new("Folder"); ls.Name = "leaderstats"; ls.Parent = p
	local m = Instance.new("IntValue"); m.Name = "Dinheiro"; m.Parent = ls
	for _, n in {"Vara", "Mochila", "ProxVara", "ProxMochila"} do
		local v = Instance.new("StringValue"); v.Name = n; v.Parent = ls
	end
	refresh(p)
end)
Players.PlayerRemoving:Connect(function(p) state[p] = nil end)

local function roll(rod)
	local ws, total = {}, 0
	for i, f in FISH do
		ws[i] = f.w * (f.value >= 30 and rod.luck or 1)
		total += ws[i]
	end
	local r = math.random() * total
	for i, f in FISH do
		r -= ws[i]
		if r <= 0 then return f end
	end
	return FISH[1]
end

local function prompt(part, action, object, hold, cb)
	local pp = Instance.new("ProximityPrompt")
	pp.ActionText, pp.ObjectText, pp.HoldDuration = action, object, hold
	pp.MaxActivationDistance, pp.RequiresLineOfSight = 12, false
	pp.Parent = part
	pp.Triggered:Connect(function(p) if state[p] then cb(p, state[p]) end end)
end

local function fish(p, s)
	if s.busy then return end
	if #s.bag >= cap(s) then say(p, "🎒 Mochila cheia! Venda seus peixes."); return end
	s.busy = true
	local rod = RODS[s.rod]
	say(p, "🎣 Pescando...")
	task.wait(rod.cd)
	if state[p] then
		local f = roll(rod)
		table.insert(s.bag, f)
		say(p, "🐟 Pescou: " .. f.name .. " ($" .. f.value .. ")")
		refresh(p)
		s.busy = false
	end
end

local function sell(p, s)
	if #s.bag == 0 then say(p, "Mochila vazia."); return end
	local total, n = 0, #s.bag
	for _, f in s.bag do total += f.value end
	s.money += total
	s.bag = {}
	say(p, "💰 Vendeu " .. n .. " peixes por $" .. total)
	refresh(p)
end

local function buyRod(p, s)
	local nr = RODS[s.rod + 1]
	if not nr then say(p, "Você já tem a melhor vara!"); return end
	if s.money < nr.price then say(p, "Faltam $" .. (nr.price - s.money) .. " para a " .. nr.name); return end
	s.money -= nr.price
	s.rod += 1
	say(p, "🎣 Nova vara: " .. nr.name .. "!")
	refresh(p)
end

local function buyBag(p, s)
	if s.bagLv >= BAG_MAX then say(p, "Mochila no máximo!"); return end
	local price = bagPrice(s.bagLv)
	if s.money < price then say(p, "Faltam $" .. (price - s.money) .. " para a mochila maior"); return end
	s.money -= price
	s.bagLv += 1
	say(p, "🎒 Mochila agora carrega " .. cap(s) .. " peixes!")
	refresh(p)
end

for _, part in workspace:GetChildren() do
	if part.Name:match("^FishSpot") then prompt(part, "Pescar", "Ponto de pesca", 0.5, fish) end
end
prompt(workspace.SellStand, "Vender peixes", "Peixaria", 0.3, sell)
prompt(workspace.RodShop, "Comprar próxima vara", "Loja de varas", 0.5, buyRod)
prompt(workspace.BagShop, "Mochila maior", "Loja de mochilas", 0.5, buyBag)
