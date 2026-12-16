-- A cultist of the Earth Titan's rib plateau (titan_layout.add_plateau_cultists): brought onto the plateau by
-- titan_fight.lua, far over the valley from its waiting place (its home). It never walks "home" - off the titan's back:
-- losing the king it stands where it is and watches for him (the ready ReturnHome state replaced by the Idle one).

function OnStart()
    if not this.enemy then return end
    this.enemy:addState("ReturnHome", {
        enter = function(entity) entity.enemy:stop() end,
        update = function(entity, deltaTime) return "Idle" end
    })
end
