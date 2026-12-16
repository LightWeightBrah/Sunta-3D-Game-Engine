-- The God of Chains (titan_layout.add_god_of_chains): brought into the shrine on the titan's back by
-- titan_shrine_door.lua, blind there (so he does not walk out of the open door to the king) while the fog in the door
-- is open - he sees the king only once it has closed behind him (and again after a death of the king opens it).

local SIGHT = 30.0

local fog = nil
local seeing = nil

function OnStart()
    fog = this.world:find("Arena Shrine of Chains Fog")
end

function OnUpdate(deltaTime)
    if not this.enemy or this.enemy.isDormant then return end
    local closed = fog ~= nil and fog.fogGate ~= nil and fog.fogGate.isClosed
    if closed ~= seeing then
        seeing = closed
        this.enemy.sightDistance = closed and SIGHT or 0.0
        print("GOD: " .. (closed and "the fog closes, the God of Chains sees the king" or "the God of Chains waits, blind"))
    end
end
