-- A censer swinging on a long chain from the vault (a trap of the sunken monastery, build_scene.swinging_censer).
-- This entity is the chain's top, the pivot: the chain and the censer hang under it, so turning it about its X axis
-- swings them across the way (along the world's Z). Where the bowl meets the king it hurts him and swats him aside,
-- out of its path (along the world's X, the way he is from the chain, a little along the swing) - thrown along the
-- swing he stayed in its path and was struck again as he rose (the test, 2026-12-14). Not while he rolls through it
-- (the engine's damage skips a roll). Its light follows the bowl.
-- A censer with "Still" in its name only sways a little and hurts no one (the ones by the abbot's altar).
-- (the QA, 2026-12-15: it struck the king twice mid-fight and never the knight he fought: it is no one's, it strikes
-- the monastery's knights and cultists as it does the king - a lure for the one who reads it)

-- (the QA, 2026-12-14: thrown 0.5 m into a pew and struck again 1.6 s later, still stunned (1.26 s) - 56 a pass. Now
-- it hurts a little, throws him 2.2 m out of its plane (nothing stands within 2.5 m of it, build_scene) and rests
-- longer than the stun and a walk out; its bowl glows hottest at the bottom of its swing, a trail drawing its arc)
local amplitude = 28.0     -- degrees to each side (the bowl ~3 m out, short of the nave's pillars)
local period = 3.4         -- seconds for a swing there and back
local bowlBelow = 2.1      -- meters from the censer's ring down to the middle of its bowl
local reach = 0.85         -- how near to the king's middle line the bowl hurts (meters)
local damage = 16.0
local throw = 2.2          -- meters the blow throws him
local rest = 3.0           -- seconds before it can hurt again
local shake = 0.35
local coldGlow = 0.8       -- the bowl's glow at the ends of its swing
local hotGlow = 4.5        -- and at its bottom, fastest

local chain = 0.0          -- the chain's length (the censer's place under the pivot, read at the start)
local length = 0.0
local clock = 0.0
local isStill = false
local player = nil
local targets = {}         -- the king and the monastery's keepers within reach of its arc
local cooldowns = {}
local keepers = {"Monastery Knight", "Monastery Knight 2", "Monastery Cultist", "Monastery Cultist 2"}
local light = nil
local pivot = nil
local bowlModel = nil

function OnStart()
    pivot = this.transform.position
    local censer = this:findChild(this.name .. " Bowl")
    -- (its place is its own under the pivot, or the world's: either way the drop below the pivot)
    local y = censer and censer.transform.position.y or -4.3
    chain = y < 0.0 and -y or pivot.y - y
    length = chain + bowlBelow
    isStill = string.find(this.name, "Still") ~= nil
    if isStill then
        amplitude = 4.0
        period = 6.0
    end
    -- (a number in the name sets it apart: the censers of a row don't swing together)
    local number = tonumber(string.match(this.name, "%d+")) or 0
    clock = number * period * 0.37
    player = this.world:find("Player")
    if player then table.insert(targets, player) end
    for _, name in ipairs(keepers) do
        local keeper = this.world:find(name)
        if keeper and keeper.health then table.insert(targets, keeper) end
    end
    light = this.world:find(this.name .. " Light")
    if not isStill and censer then bowlModel = censer.model end
end

local function Angle(time)
    return amplitude * math.sin(time / period * 2.0 * math.pi)
end

-- The middle of the bowl in the world when the chain is turned 'degrees' about X (the engine's right-handed turn:
-- straight down (0, -L, 0) goes to (0, -L cos, -L sin))
local function Bowl(degrees)
    local radians = math.rad(degrees)
    return vec3(pivot.x, pivot.y - length * math.cos(radians), pivot.z - length * math.sin(radians))
end

-- the nearest point of a body (feet to head) to the bowl: within reach it is hurt and swatted out of the swing's plane
-- (the side of the chain it is on), a little the way the bowl is going
local function Strike(index, target, bowl)
    local feet = target.transform.position
    local y = math.max(feet.y + 0.2, math.min(bowl.y, feet.y + 1.9))
    local offset = vec3(bowl.x - feet.x, bowl.y - y, bowl.z - feet.z)
    if offset:length() > reach then return end

    cooldowns[index] = rest
    target.health:damage(damage)
    local ahead = Bowl(Angle(clock + 0.05))
    local along = ahead.z - bowl.z >= 0.0 and 0.45 or -0.45
    local aside = feet.x >= pivot.x and 1.0 or -1.0
    if target.characterActions and target.characterActions.action ~= "roll" then
        target.characterActions:knockBack(vec3(aside, 0.0, along), throw)
        if target == player then this.world:shakeCamera(shake) end
        this.world:burst("Hit Sparks", vec3(bowl.x, bowl.y, bowl.z), 30)
    end
end

function OnUpdate(deltaTime)
    clock = clock + deltaTime
    local degrees = Angle(clock)
    this.transform.rotation = vec3(degrees, 0.0, 0.0)
    local bowl = Bowl(degrees)
    if light then light.transform.position = vec3(bowl.x, bowl.y + 0.2, bowl.z) end
    if bowlModel then
        local swing = math.abs(math.cos(clock / period * 2.0 * math.pi))
        bowlModel.emissiveStrength = coldGlow + (hotGlow - coldGlow) * swing * swing
    end
    if isStill then return end
    for index, target in ipairs(targets) do
        cooldowns[index] = math.max((cooldowns[index] or 0.0) - deltaTime, 0.0)
        if cooldowns[index] <= 0.0 and not target.health.isDead then
            Strike(index, target, bowl)
        end
    end
end
