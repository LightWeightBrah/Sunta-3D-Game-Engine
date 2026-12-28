#include "Core/SuntaPreCompiled.h"
#include "TestBot.h"
#include "HealthComponent.h"
#include "TerrainSystem.h"

#include "CombatLog.h"
#include "LockOnComponent.h"
#include "LockOnSystem.h"
#include "LockOnTargetComponent.h"
#include "EnemyComponent.h"
#include "EntityName.h"
#include "CharacterControllerComponent.h"
#include "CharacterActionsComponent.h"
#include "FollowCameraComponent.h"
#include "CharacterControllerSystem.h"
#include "CutsceneSystem.h"
#include "ClimbSystem.h"
#include "EnemyContext.h"
#include "EnemySystem.h"
#include "GameplayMath.h"
#include <deque>
#include "DeveloperCheats.h"
#include "PickupSystem.h"
#include "WrathComponent.h"
#include "Core/EngineTime.h"
#include "Core/InputPlayback.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"

namespace Sunta
{

namespace
{

constexpr float AttackEverySeconds = 0.35f;
constexpr float AttackReachExtra   = 0.6f; // attacks start this much farther than the distance it keeps
constexpr float SwitchTargetWithin = 15.0f; // a protected target is left only for one this near (one in the same fight)

bool  isRegistered	 = false;
bool  keepsLock		 = false;
std::string lockName;
float now			 = 0.0f;
float approachUntil	 = -1.0f;
// "walkto X Z [run]": the camera turns to the point and W (and Shift) carry the player there - a walk through the world
// for a recorded playthrough
bool      hasWalkTarget = false;
glm::vec3 walkTarget    = glm::vec3(0.0f);
bool      walkRuns      = false;
// "walkto X Z lock" (or "lockrun"): the lock is kept and W/A/S/D carry the player there round the locked enemy (a walk that keeps a
// lock - the horseman's reviews could not test a king walking while locked on)
bool      walkKeepsLock = false;
char      heldWalkKeys[5] = "";
// Points asked while it still walks to one wait their turn (a walk cut short by the next one went off its path)
struct WalkPoint
{
	glm::vec3 point;
	bool      runs;
};
std::deque<WalkPoint> walkQueue;
bool      isRunHeld     = false;
float approachDistance = 1.2f;
float fightUntil	 = -1.0f;
float deflectUntil	 = -1.0f; // "deflect": the block raised just before each enemy blow that is coming
float blockReleaseAt = -1.0f;
float nextAttackAt	 = 0.0f;
bool  isWalking		 = false;
bool  unlockRequested = false;
int   freezeChange	 = 0; // +1 freeze the enemies, -1 let them think again
bool  hasTeleport	 = false;
bool  wantsWhere	 = false;
unsigned int lastTargetID = 0;
glm::vec3 teleportTo{ 0.0f };

// ===== Reviewing animations in a real fight (the full syntax: the comment at the top of Core/InputPlayback.cpp) =====

constexpr float StateWithinMeters	 = 25.0f; // "state on" writes the characters this near the player
constexpr float SideTargetWithin	 = 6.0f;  // "camera side" frames the nearest enemy this near when nothing is locked on
constexpr float LookAtBodyHeight	 = 1.0f;  // the review camera looks at this height above the feet (the middle of a body)
constexpr float CalmCooldownSeconds	 = 5.0f;  // a calm enemy's attack cooldown never drops below this
constexpr float ForcedAttackSeconds	 = 0.5f;  // "enemyattack" asks this long at most for the action to start

enum class ReviewCamera { Off, Side, Fixed, Fly, Orbit };

ReviewCamera reviewCamera = ReviewCamera::Off;
bool		 hasCameraCommand = false;
std::string	 cameraCommand; // the words after "camera", read in AfterFrame (it knows the entities)
glm::vec3	 sideDirection{ 1.0f, 0.0f, 0.0f }; // fixed when "camera side" runs
float		 sideDistance = 4.0f;
float		 sideHeight	  = 1.2f;
unsigned int sideTargetID = 0; // 0: the camera frames the player alone
glm::vec3	 fixedEye{ 0.0f };
glm::vec3	 fixedLook{ 0.0f };

// "camera fly" and "camera orbit": the moving shots of a trailer
constexpr float FilmFocusFollowRate = 14.0f;	  // how fast the orbit's middle catches up with a moving player (per second)
constexpr float FilmSwayMeters		= 0.018f; // the slow sway of a held camera
float	  filmSeconds  = 0.0f; // since the shot began
float	  filmDuration = 1.0f;
glm::vec3 flyFromEye{ 0.0f };
glm::vec3 flyFromLook{ 0.0f };
glm::vec3 gameForward{ 0.0f, 0.0f, -1.0f }; // where the game's own camera looks while a film camera has its place
bool	  hasGameForward = false;
glm::vec3 lastEye{ 0.0f }; // where the review camera stood last: a flight starts there
glm::vec3 lastLook{ 0.0f };
glm::vec3 orbitFocus{ 0.0f };
float	  orbitBaseYaw = 0.0f; // the direction behind the player when the shot began (radians)
glm::vec2 orbitDegrees{ 0.0f }; // from, to
glm::vec2 orbitDistance{ 4.0f };
glm::vec2 orbitHeight{ 1.2f };
float	  orbitLookHeight = LookAtBodyHeight; // higher for a tall enemy

bool writesStates = false;
// 'state on METERS': the characters within that many meters are written (default StateWithinMeters)
float stateMeters = 0.0f;

struct PlaceRequest
{
	std::string name;
	float		right	 = 0.0f;
	float		ahead	 = 0.0f;
	bool		hasYaw	 = false;
	float		yawDegrees = 0.0f;
};
std::vector<PlaceRequest> placeRequests;
// 'give ITEM' (into the player's inventory) and 'wrath N' (the player's wrath set), done on the next update
std::vector<std::string> giveRequests;
float wrathRequest = -1.0f;
// "stain 0.6": the player covered that much in blood (its Health's stain color), 0 washes it
float stainRequest = -1.0f;

// "enemyattack": the action is asked for every frame until the enemy starts it (its own state may ask for another
// thing in the same frame), or for the 'hold' seconds of a block
struct AttackRequest
{
	std::string		name;
	std::string		action;
	float			holdSeconds = 0.0f;
	unsigned int	entityID	= 0;
	float			until		= -1.0f;
};
std::vector<AttackRequest> attackRequests;

std::vector<std::pair<std::string, bool>> calmRequests; // name ("all": every enemy), calm or not
std::unordered_set<unsigned int>		  calmEnemies;
bool									  isEveryEnemyCalm = false;

// "grab NAME U V" (the player holds that Climbable at once) and "shake NAME SECONDS" (ClimbSystem::Shake)
struct ClimbRequest
{
	bool        isShake = false;
	std::string name;
	float       first  = 0.0f;
	float       second = 0.0f;
};
std::vector<ClimbRequest> climbRequests;

float ToFloat(const std::string& text, float fallback)
{
	try { return text.empty() ? fallback : std::stof(text); }
	catch (...) { return fallback; }
}

bool Handle(const std::string& command, const std::string& a, const std::string& b, const std::string& c, float)
{
	if (command == "lockon")
	{
		keepsLock = true;
		lockName  = a; // ("lockon NAME": that one while it lives, then the nearest again)
		hasWalkTarget = false; // (locked on, W goes to the enemy: a walk still on went after it for good)
		walkQueue.clear();
	}
	else if (command == "unlock")
	{
		keepsLock = false;
		unlockRequested = true;
	}
	else if (command == "teleport")
	{
		hasTeleport = true;
		teleportTo	= { ToFloat(a, 0.0f), ToFloat(b, 0.0f), ToFloat(c, 0.0f) };
	}
	else if (command == "grab")
		climbRequests.push_back({ false, a, ToFloat(b, 0.0f), ToFloat(c, 0.0f) });
	else if (command == "shake")
		climbRequests.push_back({ true, a, ToFloat(b, 3.0f), 0.0f });
	else if (command == "where")
		wantsWhere = true; // the player's place and target, written to the combat log
	else if (command == "freeze")
		freezeChange = 1;
	else if (command == "unfreeze")
		freezeChange = -1;
	else if (command == "approach")
	{
		approachDistance = ToFloat(a, 1.2f);
		approachUntil	 = now + ToFloat(b, 5.0f);
	}
	else if (command == "walkto")
	{
		const glm::vec3 point(ToFloat(a, 0.0f), 0.0f, ToFloat(b, 0.0f));
		if (hasWalkTarget)
			walkQueue.push_back({ point, c == "run" || c == "lockrun" });
		else
		{
			walkTarget    = point;
			walkRuns      = c == "run" || c == "lockrun";
			hasWalkTarget = true;
		}
		walkKeepsLock = c == "lock" || c == "lockrun"; // ("lockrun": running, the lock kept)
		if (!walkKeepsLock)
		{
			unlockRequested = true;
			keepsLock = false;
		}
	}
	else if (command == "walkstop")
	{
		hasWalkTarget = false;
		walkQueue.clear();
	}
	else if (command == "give")
		giveRequests.push_back(a);
	else if (command == "wrath")
		wrathRequest = ToFloat(a, 100.0f);
	else if (command == "stain")
		stainRequest = ToFloat(a, 0.6f);
	else if (command == "immortal")
		DeveloperCheats::isPlayerImmortal = a != "off"; // (no notification: F1 shows one, over a recorded playthrough)
	else if (command == "deflect")
		deflectUntil = now + ToFloat(a, 10.0f);
	else if (command == "place")
	{
		// (the whole rest of the line: NAME DX DZ [YAWDEG])
		std::istringstream words(a);
		PlaceRequest	   request;
		std::string		   right, ahead, yaw;
		words >> request.name >> right >> ahead >> yaw;
		request.right	   = ToFloat(right, 0.0f);
		request.ahead	   = ToFloat(ahead, 2.0f);
		request.hasYaw	   = !yaw.empty();
		request.yawDegrees = ToFloat(yaw, 0.0f);
		placeRequests.push_back(request);
	}
	else if (command == "enemyattack")
		attackRequests.push_back({ a, b.empty() ? "light" : b, ToFloat(c, 0.0f) });
	else if (command == "calm")
		calmRequests.push_back({ a, b != "off" });
	else if (command == "timescale")
		EngineTime::timeScale = glm::clamp(ToFloat(a, 1.0f), 0.01f, 10.0f);
	else if (command == "state")
	{
		writesStates = a != "off";
		stateMeters  = ToFloat(b, 0.0f);
	}
	else if (command == "hud")
		DeveloperCheats::isHUDHidden = a == "off";
	else if (command == "camera")
	{
		hasCameraCommand = true;
		cameraCommand	 = a;
	}
	else if (command == "fight")
	{
		keepsLock		 = c != "free"; // "free": attack without locking on (the camera can look from aside)
		fightUntil		 = now + ToFloat(a, 10.0f);
		approachDistance = ToFloat(b, 1.1f);
		approachUntil	 = c == "stay" ? -1.0f : fightUntil; // "stay": locked on, but it waits where it stands
	}
	else
		return false;

	CombatLog::Event("bot," + command + " " + a + " " + b);
	return true;
}

glm::vec3 PositionOf(EntityManager& entityManager, unsigned int entityID)
{
	const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID);
	return world ? glm::vec3(world->matrix[3]) : glm::vec3(0.0f);
}

bool IsAlive(EntityManager& entityManager, unsigned int entityID)
{
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(entityID);
	return !health || !health->isDead;
}

// The player's Lock On (the one the keyboard controls)
LockOnComponent* FindPlayerLockOn(EntityManager& entityManager, unsigned int& outPlayerID)
{
	for (LockOnComponent& lockOn : entityManager.GetAllComponents<LockOnComponent>())
	{
		if (lockOn.isPlayerControlled)
		{
			outPlayerID = entityManager.GetEntityIDForComponent(lockOn);
			return &lockOn;
		}
	}
	return nullptr;
}

// Worth hitting: alive, awake and not kept from harm by a script (a boss behind his summon: the bot turns to the summon)
bool IsWorthHitting(EntityManager& entityManager, unsigned int entityID)
{
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(entityID);
	const EnemyComponent*  enemy  = entityManager.GetComponent<EnemyComponent>(entityID);
	return IsAlive(entityManager, entityID) && !(health && health->isInvulnerable) && !(enemy && enemy->isDormant);
}

// Locked on the nearest enemy worth hitting; on a protected one only while there is no other
bool TryFindByScriptName(EntityManager& entityManager, const std::string& name, unsigned int& outEntityID);

void KeepLocked(EntityManager& entityManager, LockOnComponent& lockOn, unsigned int playerID)
{
	unsigned int namedID = 0;
	if (!lockName.empty() && TryFindByScriptName(entityManager, lockName, namedID) && IsAlive(entityManager, namedID))
	{
		if (!lockOn.hasTarget || lockOn.targetEntityID != namedID)
			LockOnSystem::TrySetTarget(entityManager, lockOn, namedID);
		return;
	}
	lockName.clear();

	const bool hasLivingTarget = lockOn.hasTarget && IsAlive(entityManager, lockOn.targetEntityID);
	if (hasLivingTarget && IsWorthHitting(entityManager, lockOn.targetEntityID))
		return;

	const glm::vec3 player = PositionOf(entityManager, playerID);
	unsigned int	nearest = 0;
	float			nearestDistance = hasLivingTarget ? SwitchTargetWithin : lockOn.maxDistance * 2.0f;

	for (LockOnTargetComponent& target : entityManager.GetAllComponents<LockOnTargetComponent>())
	{
		const unsigned int targetID = entityManager.GetEntityIDForComponent(target);
		if (targetID == playerID || !IsAlive(entityManager, targetID))
			continue;
		// While locked on a protected one, only a target worth hitting replaces it
		if (hasLivingTarget && (targetID == lockOn.targetEntityID || !IsWorthHitting(entityManager, targetID)))
			continue;

		const float distance = glm::length(PositionOf(entityManager, targetID) - player);
		if (distance < nearestDistance)
		{
			nearestDistance = distance;
			nearest			= targetID;
		}
	}

	if (nearest != 0)
		LockOnSystem::TrySetTarget(entityManager, lockOn, nearest);
}

// The keys of the eight directions nearest to 'relativeDegrees' off the camera's look (0: W, 90: A, -90: D)
void HoldWalkKeys(bool walk, float relativeDegrees)
{
	std::string wanted;
	if (walk)
	{
		const float radians = glm::radians(relativeDegrees);
		const float ahead = std::cos(radians);
		const float left  = std::sin(radians);
		if (ahead > 0.38f)  wanted += 'W';
		if (ahead < -0.38f) wanted += 'S';
		if (left > 0.38f)   wanted += 'A';
		if (left < -0.38f)  wanted += 'D';
	}
	const std::string held = heldWalkKeys;
	for (char key : held)
		if (wanted.find(key) == std::string::npos)
			InputPlayback::ReleaseKey(std::string(1, key));
	for (char key : wanted)
		if (held.find(key) == std::string::npos)
			InputPlayback::PressKey(std::string(1, key));
	std::snprintf(heldWalkKeys, sizeof(heldWalkKeys), "%s", wanted.c_str());
}

void SetWalking(bool walk)
{
	if (walk == isWalking)
		return;

	isWalking = walk;
	if (walk)
		InputPlayback::PressKey("W");
	else
		InputPlayback::ReleaseKey("W");
}

// An enemy near the player whose blow is about to land: its swing is this close to the part that hurts
// (in seconds of the blow, measured by how fast its progress grows: as a share of the clip, the 2.5 s blows of a slow
// giant raised the block 0.18 s early and lowered it just before the censer landed - QA of the monastery, 2026-12-15)
constexpr float DeflectLeadSeconds  = 0.12f;
constexpr float DeflectNear         = 4.0f;
constexpr float WalkArrivedMeters        = 1.2f;
constexpr float WalkTurnDegreesPerSecond = 160.0f;
constexpr float WalkPitchDegrees         = 8.0f;
constexpr float DeflectHoldSeconds  = 0.3f;
constexpr float FinisherReach       = 2.5f;

// A blow about to land on the player: true, and how long until its hit window ends (the block is held through it)
bool IsBlowComing(EntityManager& entityManager, unsigned int playerID, float now, float& outSecondsToWindowEnd)
{
	// Each attacker's progress a frame ago: how fast its blow plays
	static std::unordered_map<unsigned int, std::pair<float, float>> lastProgress; // id -> (time, progress)
	const glm::vec3 player = PositionOf(entityManager, playerID);
	bool isComing = false;
	for (CharacterActionsComponent& actions : entityManager.GetAllComponents<CharacterActionsComponent>())
	{
		const unsigned int id = entityManager.GetEntityIDForComponent(actions);
		if (id == playerID || !actions.IsAttacking() || glm::length(PositionOf(entityManager, id) - player) > DeflectNear)
		{
			lastProgress.erase(id);
			continue;
		}
		const auto last = lastProgress.find(id);
		const float rate = (last != lastProgress.end() && now > last->second.first && actions.actionProgress > last->second.second)
			? (actions.actionProgress - last->second.second) / (now - last->second.first) : 0.0f;
		lastProgress[id] = { now, actions.actionProgress };
		if (rate <= 0.0f)
			continue;
		const float hitFrom = actions.GetHitFrom();
		const float secondsToHit = (hitFrom - actions.actionProgress) / rate;
		if (secondsToHit >= 0.0f && secondsToHit <= DeflectLeadSeconds)
		{
			isComing = true;
			outSecondsToWindowEnd = glm::max(outSecondsToWindowEnd, (actions.GetHitTo() - actions.actionProgress) / rate);
		}
	}
	return isComing;
}

// An entity by its Tag; a script writes a space as '_' ("Hollow_Knight": the words of a line are split at spaces)
bool TryFindByScriptName(EntityManager& entityManager, const std::string& name, unsigned int& outEntityID)
{
	if (TryFindEntityByName(entityManager, name, outEntityID))
		return true;
	std::string spaced = name;
	std::replace(spaced.begin(), spaced.end(), '_', ' ');
	if (spaced != name && TryFindEntityByName(entityManager, spaced, outEntityID))
		return true;
	SUNTA_ENGINE_LOG_WARNING("TestBot: no entity named '{0}'", name);
	return false;
}

// Where an entity looks, on the ground (an entity looks along -Z)
glm::vec3 ForwardOf(EntityManager& entityManager, unsigned int entityID)
{
	const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID);
	glm::vec3 forward = world ? -glm::vec3(world->matrix[2]) : glm::vec3(0.0f, 0.0f, -1.0f);
	forward.y = 0.0f;
	return glm::length(forward) > 0.0001f ? glm::normalize(forward) : glm::vec3(0.0f, 0.0f, -1.0f);
}

// The yaw of a Transform that looks along 'direction' (0 looks along -Z)
float YawLookingAlong(const glm::vec3& direction)
{
	return glm::degrees(std::atan2(-direction.x, -direction.z));
}

// The action names of the Lua enemy:attack(...)
CharacterAction ParseEnemyAction(const std::string& name)
{
	if (name == "heavy")    return CharacterAction::HeavyAttack;
	if (name == "roll")     return CharacterAction::Roll;
	if (name == "backstep") return CharacterAction::Backstep;
	if (name == "parry")    return CharacterAction::Parry;
	if (name == "leap")     return CharacterAction::LeapAttack;
	if (name == "block")    return CharacterAction::Block;
	if (name == "jump")     return CharacterAction::Jump;
	return CharacterAction::LightAttack;
}

// "place": the enemy stands where the test wants to see it, awake, facing the player (or turned as asked), and makes
// that place its home (it would walk back to the old one when it loses the player)
void Place(EntityManager& entityManager, unsigned int playerID, const PlaceRequest& request)
{
	unsigned int entityID = 0;
	if (!TryFindByScriptName(entityManager, request.name, entityID))
		return;
	TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityID);
	if (!transform)
		return;

	const glm::vec3 player	= PositionOf(entityManager, playerID);
	const glm::vec3 forward = ForwardOf(entityManager, playerID);
	const glm::vec3 right	= glm::normalize(glm::cross(forward, glm::vec3(0.0f, 1.0f, 0.0f)));

	glm::vec3 place = player + right * request.right + forward * request.ahead;
	float ground = 0.0f;
	if (TerrainSystem::TryGetHeight(entityManager, place.x, place.z, ground) && ground > place.y)
		place.y = ground;

	glm::vec3 toPlayer = player - place;
	toPlayer.y = 0.0f;
	const float yawDegrees = request.hasYaw ? request.yawDegrees
		: (glm::length(toPlayer) > 0.001f ? YawLookingAlong(glm::normalize(toPlayer)) : transform->rotation.y);

	transform->position			  = place;
	transform->rotationQuaternion = glm::angleAxis(glm::radians(yawDegrees), glm::vec3(0.0f, 1.0f, 0.0f));
	transform->SyncEulerFromQuaternion();
	transform->isDirty			  = true;

	if (CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(entityID))
		controller->moveDirection = glm::vec3(0.0f);

	if (EnemyComponent* enemy = entityManager.GetComponent<EnemyComponent>(entityID))
	{
		if (enemy->isDormant)
			EnemySystem::SetDormant(entityManager, entityID, false);
		enemy->homePosition	  = place;
		enemy->homeYawDegrees = yawDegrees;
	}

	CombatLog::Event("bot,placed " + request.name + " " + std::to_string(place.x) + " " + std::to_string(place.y) + " "
		+ std::to_string(place.z) + " yaw " + std::to_string(yawDegrees));
}

// "enemyattack": asked through the enemy's own commands, as the Lua enemy:attack(...) does
void KeepAskingForAttacks(EntityManager& entityManager)
{
	for (AttackRequest& request : attackRequests)
	{
		if (request.until < 0.0f)
		{
			if (!TryFindByScriptName(entityManager, request.name, request.entityID))
				request.entityID = 0;
			request.until = now + (request.holdSeconds > 0.0f ? request.holdSeconds : ForcedAttackSeconds);
		}
		else if (request.holdSeconds <= 0.0f)
		{
			// Started (asked once more it would chain the next blow of a combo): done
			const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(request.entityID);
			if (actions && actions->currentAction == ParseEnemyAction(request.action))
				request.until = now;
		}

		if (request.entityID != 0 && now < request.until)
		{
			EnemyContext context(entityManager, request.entityID, 0.0f);
			if (context.IsValid())
				context.RequestAction(ParseEnemyAction(request.action));
		}
	}
	attackRequests.erase(std::remove_if(attackRequests.begin(), attackRequests.end(),
		[](const AttackRequest& request) { return request.until >= 0.0f && now >= request.until; }), attackRequests.end());
}

constexpr float CalmHealth = 2000.0f;

// "calm": awake, but never attacking on its own (its attack cooldown kept long). A forced "enemyattack" still works
void KeepCalm(EntityManager& entityManager)
{
	for (const auto& [name, isCalm] : calmRequests)
	{
		if (name == "all")
		{
			isEveryEnemyCalm = isCalm;
			if (!isCalm)
				calmEnemies.clear();
			continue;
		}
		unsigned int entityID = 0;
		if (!TryFindByScriptName(entityManager, name, entityID))
			continue;
		if (isCalm)
		{
			calmEnemies.insert(entityID);
			if (EnemyComponent* enemy = entityManager.GetComponent<EnemyComponent>(entityID); enemy && enemy->isDormant)
				EnemySystem::SetDormant(entityManager, entityID, false);
		}
		else if (calmEnemies.erase(entityID) > 0)
		{
			// (no longer calm: the long cooldown it was kept under goes too - it stood 5 s in reach before its first
			// blow, and a review took that for the enemy's own passivity)
			if (EnemyComponent* enemy = entityManager.GetComponent<EnemyComponent>(entityID))
				enemy->attackCooldownLeft = 0.0f;
		}
	}
	calmRequests.clear();

	// (a calm enemy is a sparring dummy: its health is kept full, so a review's later scenes still have it standing -
	// the king's combo and heavy killed the hollow knight before its blows on his guard were to be filmed)
	for (EnemyComponent& enemy : entityManager.GetAllComponents<EnemyComponent>())
	{
		const unsigned int enemyID = entityManager.GetEntityIDForComponent(enemy);
		if (!isEveryEnemyCalm && !calmEnemies.count(enemyID))
			continue;
		enemy.attackCooldownLeft = glm::max(enemy.attackCooldownLeft, CalmCooldownSeconds);
		// (and deep enough that one blow can't end it either: a riposte of the king's took the knight's 120 at once)
		if (HealthComponent* health = entityManager.GetComponent<HealthComponent>(enemyID); health && !health->isDead)
		{
			health->maxHealth     = glm::max(health->maxHealth, CalmHealth);
			health->currentHealth = health->maxHealth;
		}
	}
}

// What "camera orbit" turns around: the player, or the middle between it and its locked target
glm::vec3 GetOrbitFocus(EntityManager& entityManager, unsigned int playerID)
{
	const glm::vec3 player = PositionOf(entityManager, playerID);
	const LockOnComponent* lockOn = entityManager.GetComponent<LockOnComponent>(playerID);
	if (lockOn && lockOn->hasTarget && IsAlive(entityManager, lockOn->targetEntityID))
		return 0.5f * (player + PositionOf(entityManager, lockOn->targetEntityID));
	return player;
}

// "camera ...": read once the entities are known. The side of "camera side" is chosen now and kept
void StartReviewCamera(EntityManager& entityManager)
{
	std::istringstream words(cameraCommand);
	std::string first;
	words >> first;

	if (first == "off" || first.empty())
	{
		reviewCamera = ReviewCamera::Off;
		return;
	}

	unsigned int playerID = 0;
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerID))
		return;

	if (first == "side")
	{
		std::string distance, height;
		words >> distance >> height;
		sideDistance = ToFloat(distance, 4.0f);
		sideHeight	 = ToFloat(height, 1.2f);

		// The locked target, or else the nearest enemy close by
		const glm::vec3 player = PositionOf(entityManager, playerID);
		sideTargetID = 0;
		const LockOnComponent* lockOn = entityManager.GetComponent<LockOnComponent>(playerID);
		if (lockOn && lockOn->hasTarget && IsAlive(entityManager, lockOn->targetEntityID))
			sideTargetID = lockOn->targetEntityID;
		else
		{
			float nearest = SideTargetWithin;
			for (EnemyComponent& enemy : entityManager.GetAllComponents<EnemyComponent>())
			{
				const unsigned int enemyID = entityManager.GetEntityIDForComponent(enemy);
				const float distanceToEnemy = glm::length(PositionOf(entityManager, enemyID) - player);
				if (!enemy.isDormant && !enemy.isAlly && IsAlive(entityManager, enemyID) && distanceToEnemy < nearest)
				{
					nearest		 = distanceToEnemy;
					sideTargetID = enemyID;
				}
			}
		}

		// Square to the line between the two (the player's right without a target)
		glm::vec3 along = sideTargetID != 0 ? PositionOf(entityManager, sideTargetID) - player : ForwardOf(entityManager, playerID);
		along.y = 0.0f;
		along	= glm::length(along) > 0.001f ? glm::normalize(along) : glm::vec3(0.0f, 0.0f, -1.0f);
		sideDirection = glm::normalize(glm::cross(along, glm::vec3(0.0f, 1.0f, 0.0f)));
		reviewCamera  = ReviewCamera::Side;
		CombatLog::Event("bot,camera side target " + (sideTargetID != 0 ? GetEntityName(entityManager, sideTargetID) : std::string("none")));
		return;
	}

	// "camera orbit SECONDS DEGREES0 DEGREES1 DIST0 DIST1 HEIGHT0 HEIGHT1 LOOKHEIGHT"
	if (first == "orbit")
	{
		std::string values[8];
		for (std::string& value : values)
			words >> value;
		filmDuration  = glm::max(ToFloat(values[0], 4.0f), 0.01f);
		orbitDegrees  = { ToFloat(values[1], 0.0f), ToFloat(values[2], 0.0f) };
		orbitDistance = { ToFloat(values[3], 4.0f), ToFloat(values[4], ToFloat(values[3], 4.0f)) };
		orbitHeight	  = { ToFloat(values[5], 1.2f), ToFloat(values[6], ToFloat(values[5], 1.2f)) };

		orbitLookHeight = ToFloat(values[7], LookAtBodyHeight);

		const glm::vec3 behind = -ForwardOf(entityManager, playerID);
		orbitBaseYaw = std::atan2(behind.x, behind.z);
		orbitFocus	 = GetOrbitFocus(entityManager, playerID);
		filmSeconds	 = 0.0f;
		reviewCamera = ReviewCamera::Orbit;
		return;
	}

	// "camera fly SECONDS X Y Z TX TY TZ"
	const bool isFlight = first == "fly";
	if (isFlight)
	{
		std::string seconds;
		words >> seconds >> first;
		filmDuration = glm::max(ToFloat(seconds, 4.0f), 0.01f);
		filmSeconds	 = 0.0f;
		flyFromEye	 = lastEye;
		flyFromLook	 = lastLook;
	}

	// "camera X Y Z TX TY TZ"
	std::string rest[5];
	words >> rest[0] >> rest[1] >> rest[2] >> rest[3] >> rest[4];
	fixedEye	 = { ToFloat(first, 0.0f), ToFloat(rest[0], 0.0f), ToFloat(rest[1], 0.0f) };
	fixedLook	 = { ToFloat(rest[2], 0.0f), ToFloat(rest[3], 0.0f), ToFloat(rest[4], 0.0f) };
	reviewCamera = isFlight ? ReviewCamera::Fly : ReviewCamera::Fixed;
}

// The camera the follow camera moves (the scene's camera) put where the review camera wants it
void PlaceReviewCamera(EntityManager& entityManager, float deltaTime)
{
	unsigned int playerID = 0;
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerID))
		return;

	glm::vec3 eye = fixedEye, look = fixedLook;
	if (reviewCamera == ReviewCamera::Side)
	{
		// The middle of the two (the target gone or dead: the player alone)
		glm::vec3 focus = PositionOf(entityManager, playerID);
		if (sideTargetID != 0 && entityManager.IsAlive(sideTargetID) && IsAlive(entityManager, sideTargetID))
			focus = 0.5f * (focus + PositionOf(entityManager, sideTargetID));
		eye	 = focus + sideDirection * sideDistance + glm::vec3(0.0f, sideHeight, 0.0f);
		look = focus + glm::vec3(0.0f, LookAtBodyHeight, 0.0f);
	}
	else if (reviewCamera == ReviewCamera::Fly || reviewCamera == ReviewCamera::Orbit)
	{
		filmSeconds += deltaTime;
		const float part = glm::clamp(filmSeconds / filmDuration, 0.0f, 1.0f);
		if (reviewCamera == ReviewCamera::Fly)
		{
			const float eased = glm::smoothstep(0.0f, 1.0f, part);
			eye	 = glm::mix(flyFromEye, fixedEye, eased);
			look = glm::mix(flyFromLook, fixedLook, eased);
		}
		else
		{
			orbitFocus = glm::mix(orbitFocus, GetOrbitFocus(entityManager, playerID), 1.0f - std::exp(-FilmFocusFollowRate * deltaTime));
			const float yaw = orbitBaseYaw + glm::radians(glm::mix(orbitDegrees.x, orbitDegrees.y, part));
			eye	 = orbitFocus + glm::vec3(std::sin(yaw), 0.0f, std::cos(yaw)) * glm::mix(orbitDistance.x, orbitDistance.y, part)
				+ glm::vec3(0.0f, glm::mix(orbitHeight.x, orbitHeight.y, part), 0.0f);
			look = orbitFocus + glm::vec3(0.0f, orbitLookHeight, 0.0f);
		}
	}
	lastEye	 = eye;
	lastLook = look;

	if (reviewCamera == ReviewCamera::Fly || reviewCamera == ReviewCamera::Orbit)
	{
		const float t = filmSeconds;
		eye += FilmSwayMeters * glm::vec3(std::sin(t * 1.3f) + 0.5f * std::sin(t * 2.9f), std::sin(t * 1.7f + 1.0f), std::sin(t * 1.1f + 2.0f));
	}

	const glm::vec3 view = look - eye;
	if (glm::length(view) < 0.001f)
		return;
	const glm::vec3 forward = glm::normalize(view);
	// (straight up or down has no right: a tiny tilt)
	const glm::vec3 right = glm::length(glm::cross(forward, glm::vec3(0.0f, 1.0f, 0.0f))) > 0.001f
		? glm::normalize(glm::cross(forward, glm::vec3(0.0f, 1.0f, 0.0f))) : glm::vec3(1.0f, 0.0f, 0.0f);
	const glm::vec3 up = glm::cross(right, forward);

	for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
	{
		TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityManager.GetEntityIDForComponent(follow));
		if (!transform)
			continue;
		gameForward	   = transform->rotationQuaternion * glm::vec3(0.0f, 0.0f, -1.0f);
		hasGameForward = reviewCamera == ReviewCamera::Fly || reviewCamera == ReviewCamera::Orbit;
		transform->position			  = eye;
		transform->rotationQuaternion = glm::quat_cast(glm::mat3(right, up, -forward)); // a camera looks along -Z
		transform->SyncEulerFromQuaternion();
		transform->isDirty			  = true;
	}
}

}

glm::vec3 TestBot::GetControlForward(const glm::vec3& cameraForward)
{
	return hasGameForward ? gameForward : cameraForward;
}

void TestBot::AfterFrame(EntityManager& entityManager, float deltaTime, bool isCutscene)
{
	if (!InputPlayback::IsActive())
		return;

	if (hasCameraCommand)
	{
		hasCameraCommand = false;
		StartReviewCamera(entityManager);
	}
	hasGameForward = false;
	if (reviewCamera != ReviewCamera::Off && !isCutscene)
		PlaceReviewCamera(entityManager, deltaTime);

	if (writesStates)
		CombatLog::WriteFrameStates(entityManager, stateMeters > 0.0f ? stateMeters : StateWithinMeters);
}

void TestBot::Update(EntityManager& entityManager, float deltaTime)
{
	if (!InputPlayback::IsActive())
		return;

	if (!isRegistered)
	{
		isRegistered = true;
		InputPlayback::SetCommandHandler(Handle);
	}

	now += deltaTime;

	// Frozen enemies stand still (a fixed target to compare blows against)
	if (freezeChange != 0)
	{
		for (EnemyComponent& enemy : entityManager.GetAllComponents<EnemyComponent>())
		{
			enemy.isDormant = freezeChange > 0;
			if (CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(entityManager.GetEntityIDForComponent(enemy)))
				controller->moveDirection = glm::vec3(0.0f);
		}
		freezeChange = 0;
	}

	unsigned int	 playerID = 0;
	LockOnComponent* lockOn	  = FindPlayerLockOn(entityManager, playerID);
	if (!lockOn)
		return;

	// Before the enemies think: a placed enemy starts from its new place, a forced attack is asked before the enemy's
	// own state asks for something else
	for (const PlaceRequest& request : placeRequests)
		Place(entityManager, playerID, request);
	placeRequests.clear();
	for (const std::string& item : giveRequests)
		PickupSystem::AddItem(entityManager, playerID, item);
	giveRequests.clear();
	if (wrathRequest >= 0.0f)
	{
		if (WrathComponent* wrath = entityManager.GetComponent<WrathComponent>(playerID))
			wrath->currentWrath = glm::min(wrathRequest, wrath->maxWrath);
		wrathRequest = -1.0f;
	}
	if (stainRequest >= 0.0f)
	{
		const HealthComponent* health = entityManager.GetComponent<HealthComponent>(playerID);
		if (ModelComponent* model = entityManager.GetComponent<ModelComponent>(playerID))
			model->stain = glm::vec4(health ? health->stainColor : glm::vec3(0.2f, 0.025f, 0.03f), stainRequest);
		stainRequest = -1.0f;
	}
	KeepCalm(entityManager);
	KeepAskingForAttacks(entityManager);

	for (const ClimbRequest& request : climbRequests)
	{
		unsigned int targetID = 0;
		if (!TryFindEntityByName(entityManager, request.name, targetID))
		{
			CombatLog::Event("bot,climb no entity " + request.name);
			continue;
		}
		if (request.isShake)
			ClimbSystem::Shake(entityManager, targetID, request.first);
		else
			CombatLog::Event(std::string("bot,grab ") + request.name + (ClimbSystem::Grab(entityManager, playerID, targetID, request.first, request.second) ? " ok" : " failed"));
	}
	climbRequests.clear();

	if (hasTeleport)
	{
		hasTeleport = false;
		if (TransformComponent* transform = entityManager.GetComponent<TransformComponent>(playerID))
		{
			transform->position = teleportTo;
			// On a terrain's hill the player lands on its ground, not inside it
			float ground = 0.0f;
			if (TerrainSystem::TryGetHeight(entityManager, teleportTo.x, teleportTo.z, ground) && ground > transform->position.y)
				transform->position.y = ground;
			transform->isDirty	= true;
		}
	}

	if (keepsLock)
		KeepLocked(entityManager, *lockOn, playerID);
	else if (unlockRequested)
		LockOnSystem::ClearTarget(*lockOn);
	unlockRequested = false;

	// Every change of target, and a "where", go to the combat log (a test can tell where the fight went)
	const unsigned int targetID = lockOn->hasTarget ? lockOn->targetEntityID : 0;
	if (targetID != lastTargetID || wantsWhere)
	{
		const glm::vec3 place = PositionOf(entityManager, playerID);
		const std::string target = targetID != 0 ? GetEntityName(entityManager, targetID) : std::string("none");
		std::string camera;
		for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
		{
			const glm::vec3 eye = PositionOf(entityManager, entityManager.GetEntityIDForComponent(follow));
			camera = " camera " + std::to_string(eye.x) + " " + std::to_string(eye.y) + " " + std::to_string(eye.z);
		}
		CombatLog::Event(std::string(wantsWhere ? "bot,where " : "bot,target ") + target + " player " + std::to_string(place.x)
			+ " " + std::to_string(place.y) + " " + std::to_string(place.z) + camera);
		lastTargetID = targetID;
		wantsWhere	 = false;
	}

	const bool hasEnemy = lockOn->hasTarget && IsAlive(entityManager, lockOn->targetEntityID);
	float distance = 1e9f;
	if (hasEnemy)
	{
		glm::vec3 between = PositionOf(entityManager, lockOn->targetEntityID) - PositionOf(entityManager, playerID);
		between.y = 0.0f;
		distance  = glm::length(between);
	}
	else
	{
		// Unlocked (to look at the fight from aside): the nearest enemy still decides when to attack
		for (LockOnTargetComponent& target : entityManager.GetAllComponents<LockOnTargetComponent>())
		{
			const unsigned int targetID = entityManager.GetEntityIDForComponent(target);
			if (targetID == playerID || !IsAlive(entityManager, targetID))
				continue;
			glm::vec3 between = PositionOf(entityManager, targetID) - PositionOf(entityManager, playerID);
			between.y = 0.0f;
			distance  = glm::min(distance, glm::length(between));
		}
	}

	// Walking to a point: the follow camera turns to it (W goes the way the camera looks)
	bool isWalkingTo = false;
	bool isWalkingLocked = false;
	if (hasWalkTarget)
	{
		glm::vec3 toTarget = walkTarget - PositionOf(entityManager, playerID);
		toTarget.y = 0.0f;
		if (glm::length(toTarget) < WalkArrivedMeters)
		{
			hasWalkTarget = !walkQueue.empty();
			if (hasWalkTarget)
			{
				walkTarget = walkQueue.front().point;
				walkRuns   = walkQueue.front().runs;
				walkQueue.pop_front();
			}
		}
		else if (walkKeepsLock && lockOn->hasTarget)
		{
			// (the camera looks at the locked enemy: the keys go the point's way off its look)
			isWalkingLocked = true;
			for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
			{
				HoldWalkKeys(true, GameplayMath::WrapDegrees(GameplayMath::GetYawToFace(toTarget) - follow.viewYawOffsetDegrees - follow.yawDegrees));
				break;
			}
		}
		else
		{
			isWalkingTo = true;
			for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
			{
				const float wanted = GameplayMath::GetYawToFace(toTarget) - follow.viewYawOffsetDegrees;
				const float turn   = GameplayMath::WrapDegrees(wanted - follow.yawDegrees);
				follow.yawDegrees  = GameplayMath::WrapDegrees(follow.yawDegrees + glm::clamp(turn, -WalkTurnDegreesPerSecond * deltaTime,
					WalkTurnDegreesPerSecond * deltaTime));
				follow.pitchDegrees = glm::mix(follow.pitchDegrees, WalkPitchDegrees, glm::min(1.0f, 2.0f * deltaTime));
			}
		}
	}
	if (!hasWalkTarget || !walkKeepsLock || !lockOn->hasTarget)
		HoldWalkKeys(false, 0.0f);
	const bool wantsRun = (isWalkingTo || isWalkingLocked) && walkRuns;
	if (wantsRun != isRunHeld)
	{
		isRunHeld = wantsRun;
		if (wantsRun)
			InputPlayback::PressKey("Shift");
		else
			InputPlayback::ReleaseKey("Shift");
	}

	// Locked on, W walks towards the enemy (the character faces it)
	SetWalking(isWalkingTo || (now < approachUntil && hasEnemy && distance > approachDistance));

	// Deflecting: the block goes up when a blow is coming and down a moment later (each blow gets a fresh raise)
	if (blockReleaseAt > 0.0f && now >= blockReleaseAt)
	{
		InputPlayback::ReleaseKey("Mouse2");
		blockReleaseAt = -1.0f;
	}
	else if (float toWindowEnd = 0.0f; now < deflectUntil && blockReleaseAt < 0.0f && IsBlowComing(entityManager, playerID, now, toWindowEnd))
	{
		InputPlayback::PressKey("Mouse2");
		blockReleaseAt = now + glm::max(DeflectHoldSeconds, toWindowEnd);
	}

	// While deflecting, a target whose guard broke gets the finisher at once
	// (any enemy near enough, locked on or not)
	bool finishes = false;
	if (now < deflectUntil)
		for (CharacterActionsComponent& other : entityManager.GetAllComponents<CharacterActionsComponent>())
		{
			const unsigned int otherID = entityManager.GetEntityIDForComponent(other);
			if (otherID != playerID && other.IsOpenToRiposte() && glm::length(PositionOf(entityManager, otherID) - PositionOf(entityManager, playerID)) < FinisherReach)
				finishes = true;
		}
	if (finishes && now >= nextAttackAt)
		CombatLog::Event("bot,finisher");
	// The actions of the player and its target as they change (a test can tell what each did and when)
	static int lastPlayerAction = -1;
	if (const CharacterActionsComponent* p = entityManager.GetComponent<CharacterActionsComponent>(playerID); p && (int)p->currentAction != lastPlayerAction)
	{
		lastPlayerAction = (int)p->currentAction;
		CombatLog::Event("bot,player action " + std::to_string(lastPlayerAction) + " " + p->currentAnimation);
	}
	static int lastTargetAction = -1;
	if (hasEnemy)
		if (const CharacterActionsComponent* t = entityManager.GetComponent<CharacterActionsComponent>(lockOn->targetEntityID); t && (int)t->currentAction != lastTargetAction)
		{
			lastTargetAction = (int)t->currentAction;
			CombatLog::Event("bot,target action " + std::to_string(lastTargetAction));
		}

	if (((finishes) || (now < fightUntil && distance < approachDistance + AttackReachExtra)) && now >= nextAttackAt)
	{
		InputPlayback::PressKey("Mouse1");
		InputPlayback::ReleaseKey("Mouse1"); // a click within one frame still counts (IsMouseButtonDown)
		nextAttackAt = now + AttackEverySeconds;
	}
}

}
