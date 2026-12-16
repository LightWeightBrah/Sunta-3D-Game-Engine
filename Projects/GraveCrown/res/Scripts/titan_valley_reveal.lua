-- The gap into the Earth Titan's burning valley (titan_layout.py, "TitanValleyReveal": a trigger across the gap, just
-- inside it). The first time the king passes it the valley's reveal plays ("Titan Valley Reveal" and the shots cut after
-- it: the titan seen through the arch, from between its heels as it stomps, from behind the gap with its name).
-- (play() plays a cutscene only once: coming back from the valley's bonfire doesn't show it again)

local SCENE = "Titan Valley Reveal"
-- At the cut to its second shot (the heel: the king is not in it) the king is set on his mark for the wide, facing the
-- titan: wherever he crossed the gap, the wide shows him small before the gate's arch, the titan beyond it - not on the
-- line of the belt chain and the zip stake (titan_layout.py REVEAL_MARK). Skipped before that cut, he stays where he is
local HEEL_SHOT = "Titan Valley Reveal Heel"
local MARK = "Titan Reveal Mark"
local TITAN = "Earth Titan"

local played = false
local marked = false

function OnUpdate(deltaTime)
    if not played or marked then return end
    local heel = this.world:find(HEEL_SHOT)
    if not heel or not heel.cutscene or not heel.cutscene.isPlaying then return end
    marked = true
    local king = this.world:find("Player")
    local mark = this.world:find(MARK)
    local titan = this.world:find(TITAN)
    if not king or not mark then return end
    local p = mark.transform.position
    king.transform.position = p
    if titan then
        local t = titan.transform.position
        -- (a character faces -Z turned by its yaw: GameplayMath GetYawToFace)
        king.transform.rotation = vec3(0.0, math.deg(math.atan(-(t.x - p.x), -(t.z - p.z))), 0.0)
    end
    if king.physicsBody then king.physicsBody.velocity = vec3(0.0, 0.0, 0.0) end
end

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
