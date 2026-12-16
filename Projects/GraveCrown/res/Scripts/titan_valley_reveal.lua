-- The gap into the Earth Titan's burning valley (titan_layout.py, "TitanValleyReveal": a trigger across the gap, just
-- inside it). The first time the king passes it the valley's reveal plays ("Titan Valley Reveal" and the shots cut after
-- it: the titan seen through the arch, from between its heels as it stomps, from behind the gap with its name).
-- (play() plays a cutscene only once: coming back from the valley's bonfire doesn't show it again)

local SCENE = "Titan Valley Reveal"

local played = false

function OnTriggerEnter(other)
    if played or not other or other.name ~= "Player" then return end
    -- (only coming in from the north, through the gap: walking out of the valley it isn't a reveal)
    if other.transform.position.z < this.transform.position.z then return end
    -- (nor once the God of Chains is slain and the titan lies dead)
    local god = this.world:find("God of Chains")
    if god and god.health and god.health.isDead then return end
    played = true
    local shot = this.world:find(SCENE)
    if shot and shot.cutscene then
        shot.cutscene:play()
        print("TITAN: the king enters the valley: its reveal plays")
    end
end
