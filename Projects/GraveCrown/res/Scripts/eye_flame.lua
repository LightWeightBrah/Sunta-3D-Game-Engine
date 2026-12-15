-- A flame burning out of the king's eye (on each of the two eye emitters, children of his head): not all the time, which
-- would tire the eye, but in his great moments - the wrath set loose, a sword skill, the change of his weapon, a riposte
-- or a finisher. It flares up at once, streams back from the eye as he moves (the specks stay where they were born) and
-- dies down slowly after the moment ends

local flareRate  = 55.0   -- specks a second at the height of it
local fadeSeconds = 1.4   -- how long it takes to die down after the moment
local wrathRim   = 0.5    -- the king's outline brighter than this: his wrath burns (WrathSystem's rim light)

local player = nil
local heat = 0.0

local function isGreatMoment()
    local actions = player.characterActions
    local animation = actions and actions.animation or ""
    if animation:find("Skill_") or animation:find("Weapon_Transform") or animation:find("Riposte")
        or animation:find("Finisher") or animation:find("Wrath") then
        return true
    end
    return player.model ~= nil and player.model.rimGlow:length() > wrathRim
end

function OnStart()
    player = this.world:find("Player")
    if this.particles then
        this.particles.isEmitting = false
    end
end

function OnUpdate(deltaTime)
    if not player or not this.particles then return end
    if isGreatMoment() then
        heat = 1.0
    else
        heat = math.max(heat - deltaTime / fadeSeconds, 0.0)
    end
    this.particles.isEmitting = heat > 0.0
    this.particles.particlesPerSecond = flareRate * heat * heat
end
