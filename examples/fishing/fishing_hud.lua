local RS = game:GetService("ReplicatedStorage")
local Msg = RS:WaitForChild("Msg")
local gui = Instance.new("ScreenGui"); gui.ResetOnSpawn = false
gui.Parent = game.Players.LocalPlayer:WaitForChild("PlayerGui")
local l = Instance.new("TextLabel")
l.Size, l.Position = UDim2.new(0.6, 0, 0, 44), UDim2.new(0.2, 0, 0.08, 0)
l.BackgroundColor3, l.BackgroundTransparency = Color3.new(0, 0, 0), 0.4
l.TextColor3, l.TextScaled, l.Font, l.Visible = Color3.new(1, 1, 1), true, Enum.Font.FredokaOne, false
l.Parent = gui
local id = 0
Msg.OnClientEvent:Connect(function(t)
	id += 1
	local me = id
	l.Text, l.Visible = t, true
	task.delay(3, function() if id == me then l.Visible = false end end)
end)
