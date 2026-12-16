#include "Core/SuntaPreCompiled.h"
#include "MeleeEnemy.h"
#include "CharacterSoundsSystem.h"
#include "CharacterSoundsComponent.h"

#include "BaseEnemyStates.h"
#include "EnemyContext.h"
#include "EnemyStateMachine.h"
#include "EnemySystem.h"
#include "GameplayMath.h"
#include "SpellSystem.h"
#include "MountSystem.h"
#include "SightBlockers.h"
#include "LineOfSight.h"
#include "EntityName.h"
#include "Physics/Raycast.h"
#include "CharacterActionsComponent.h"
#include "CharacterActionsSystem.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "CombatLog.h"

namespace Sunta
{

namespace
{

using namespace MeleeEnemyStateNames;

// ========== Numbers used below ==========

// Closer to home than this counts as home
constexpr float ArrivedHomeDistance = 0.5f;
// An ally keeps near the player: it walks after him past this distance, runs past the second, stops within the first
constexpr float AllyFollowDistance  = 3.5f;
constexpr float AllyRunDistance     = 7.0f;
constexpr float AllyArrivedDistance = 2.0f;

// The next light attack of a combo is asked for only while the player is still about this close (times the attack distance)
constexpr float ComboReachFactor = 1.3f;

// An attack that didn't start within this time (no stamina, no animation) is given up
constexpr float AttackStartGraceSeconds = 0.2f;

// Walking home, the enemy turns back only when the player is this much closer than the give-up distance (no flickering at the border)
constexpr float SeeAgainFactor = 0.8f;
// A jousting beast going home this slow for this long stands where it is, watching
constexpr float ReturnHeldUpSpeed   = 0.3f;
constexpr float ReturnHeldUpSeconds = 2.0f;

// Chasing: a running enemy slows to a walk only this much (meters) inside its run distance, and an enemy that stopped
// to attack starts walking again only this much outside its attack distance. Without the margin a player standing
// at the border makes it switch walk/run (or walk/stand) every frame, and the weapon jumps between the poses of the two
constexpr float RunMargin  = 1.5f;
constexpr float StopMargin = 0.6f;
constexpr float LeastStandSeconds = 0.6f;  // stopped, it stands at least this long before walking on...
constexpr float FarEnoughToWalk   = 1.0f;  // ...unless the target is this much further than where it would stop

// A spell this close to landing (seconds) is dodged now: the roll is already untouchable when it arrives
constexpr float DodgeSpellSeconds = 0.3f;

// A spell is dodged with a roll to the side this often (the rest are backsteps), a blow this often
constexpr float SideRollChanceFromSpell = 0.75f;
constexpr float SideRollChanceFromBlow  = 0.35f;

// A charge past the player ends this close to the point past it (or after this long: something stood in the way)
constexpr float ChargeArrivedDistance = 2.0f;
constexpr float ChargeMostSeconds     = 7.0f;
// While the player is further than this, the charge keeps aiming past where the player is now (closer it holds its line)
constexpr float ChargeSteerUntil = 7.0f;
// The swing starts while the player will be within this far ahead of or behind the saddle when it lands
constexpr float ChargeStrikeAlong = 1.5f;
// The charge steers for a point this far ahead of itself on its line past the player
constexpr float ChargeLookAhead = 5.0f;
// Between charges it wheels at a gallop on a circle this much outside the charge's start, steering for a point this many
// degrees on round it
constexpr float WheelBeyondCharge = 3.0f;
constexpr float WheelLeadDegrees  = 45.0f;
// A beast that turns in a circle (turnRadius) charges only once its nose is within ChargeAlignDegrees of the player, this
// share of the charge's distance still away (charging mid-turn, the curved run rammed the king - the horseman's review, round 2)
constexpr float ChargeAlignDegrees   = 20.0f;
constexpr float ChargeAlignedFrom    = 0.8f;
// A charge held up (a stone, a fire) this long under this speed is given up
constexpr float ChargeHeldUpSpeed    = 1.5f;
constexpr float ChargeWalkAcrossSpeed = 0.5f;  // a player walking across a charge's way faster than this picks its side
// The line of a charge is never nearer than this share of 'chargePassSide' to where the player is now, on its side
constexpr float ChargeLineLeastShare = 0.8f;
constexpr float ChargeLeadMostSeconds = 1.5f; // a walking player is led by at most this long of his walk
constexpr float ChargeHeldUpGrace    = 1.0f;
constexpr float ChargeHeldUpSeconds  = 0.5f;
constexpr float ChargeJamSeconds     = 0.3f;  // moved on net less than ChargeJamMeters in this long, a charge is jammed
constexpr float ChargeJamMeters      = 0.3f;
constexpr float WheelProbeLow        = 0.35f; // (a bonfire is 0.7 m high: probed only at the knee, it was missed)
constexpr float WheelProbeHigh       = 1.2f;
constexpr float WheelProbeHalfWidth  = 0.75f; // (half a horse and a margin: at 0.5 the bonfire was hit 1 m off the line)
constexpr float WheelProbeSpacing    = 0.35f;
constexpr float ProbeOwnRiderMeters  = 1.2f;
constexpr float BrakeDeceleration2   = 16.0f; // twice the deceleration it can brake with
constexpr float BrakeMargin          = 2.6f;  // its nose (1.1 m ahead of its middle) and a margin
// The joust (see ChaseState::UpdateJoust)
constexpr float JoustOutBend          = 0.6f;  // riding out, its way bends this much away from the player
constexpr float JoustOutPerRadius     = 0.45f; // ...out to the charge's start and half a turning circle beyond (further,
                                               // its U-turn's far end, 22-26 m out, was among the plain's camps and stones)
constexpr float JoustOutMostSeconds   = 5.0f;  // it turns about after this long riding out anyway
constexpr float JoustLateSeconds      = 12.0f; // this long without a charge, it charges at a rougher aim...
constexpr float JoustLateAlignDegrees = 45.0f;
constexpr float JoustCarryMeters      = 5.0f;  // the line of a charge is probed this far past the player
constexpr float JoustLongestProbe     = 26.0f;
constexpr float JoustProbeStep        = 1.0f;
constexpr float JoustAvoidHoldSeconds = 0.8f;
constexpr float JoustAimMeters        = 10.0f;
constexpr float JoustMostTurnDegrees  = 70.0f;
constexpr float JoustChargeLeast      = 9.5f;  // it charges from no closer than this
constexpr float JoustAbortMeters      = 12.0f; // turning in unable to charge, it rides out again this far from the player
                                               // (charges from 5.5 m, still turning, rammed him - round 7)
constexpr float JoustHomeRamp         = 18.0f; // ...pulled the harder the further past this it is (round 9: from 26 m
                                               // only, its ride-outs climbed the monastery stair 23 m from home)
constexpr float TurnCircleMeters      = 6.0f;  // where a U-turn's circle lies, to tell which side is nearer home
constexpr float JoustFarBehindDegrees = 120.0f; // ...and at once with the player this far behind its nose
constexpr float JoustLateFromMeters   = 14.0f; // ...but only from this far (round 13: from 11-14 m at 40 deg, 7 of 16
                                               // swerved past him and missed)
constexpr float ChargeEarlyGiveUpSeconds = 1.5f; // a charge given up this soon, before its blow...
constexpr float ChargeEarlyGiveUpPause   = 0.6f; // ...waits only this long for the next
constexpr float JoustCloseOutSeconds  = 2.5f;  // a player closing on it: it rides out farther by his closing for this long
constexpr float JoustWheelDegrees     = 45.0f; // a closing player this far off its nose: it wheels round at a walk
constexpr float JoustWheelAfterSeconds = 2.0f; // a turn-in still going round him after this long wheels too...
constexpr float JoustWheelWithin      = 20.0f; // ...within this of him
constexpr float JoustWheelMostSeconds = 2.5f;  // a wheel lasts at most this long in one turn-in
constexpr float JoustWheelMargin      = 1.0f;  // ...while this much farther than a closing player's least charge distance
constexpr float JoustWheelAimDegrees  = 75.0f; // ready with a free line and him this far off its nose at the abort distance, it wheels to him
constexpr float JoustForeseeSeconds   = 1.0f;  // a turn-in's circle foreseen this far ahead...
constexpr float JoustForeseeMeters    = 2.5f;  // ...passing this near him with no charge is given up
constexpr float JoustFlipDegrees      = 80.0f; // riding out with him this near its nose and its side turning into him...
constexpr float JoustFlipLeastMeters  = 4.0f;  // ...its circle passing this near him: the side flips
constexpr float ChargeOtherSideFrom   = 10.0f; // a charge held up by a stone tries his other side only from this far
constexpr float JoustSwerveSpeed      = 3.0f;  // riding out faster than this within JoustAbortMeters, a circle into him is swerved off
constexpr float JoustGiveUpOutSeconds = 1.2f;  // a turn-in given up rides out at least this long before the next
constexpr float JoustWheelTurning     = 20.0f; // a wheel's clock runs only while it turns faster than this (deg/s)
constexpr float JoustNearAlignDegrees = 30.0f; // ready, this near its least distance, it charges this far off its nose
constexpr float JoustNearAlignMeters  = 2.0f;
constexpr float JoustCloseOutSpeed    = 3.0f;  // ...counted up to this fast
constexpr float JoustCloseChargeLeast = 7.0f;  // a player closing on it can be charged from this near
constexpr float JoustClosingSpeed     = 1.0f;  // ...closing faster than this (m/s)
constexpr float JoustLateCarryMeters  = 2.0f;  // late, a charge's line need only be free this far past the player
constexpr float JoustFarSeconds       = 1.5f;  // this long beyond its out distance (and a turning circle), it turns in
constexpr float JoustFenceMeters      = 27.0f; // its ways count as blocked going out past this far from home
                                               // (round 12: from 31 m it still pivoted 3 s inside the knights' camp)
constexpr float JoustHomeLeash        = 26.0f; // riding out, it bends back towards its home beyond this far from it
                                               // (it rode out through the monastery's portal and never came back)
constexpr float JoustBehindDegrees    = 150.0f;
constexpr float JoustSideProbeMeters  = 4.0f;
constexpr float JoustKeepClearMeters  = 6.0f;  // not charging, its line keeps this far from the player (no dry passes)
constexpr float JoustStuckSpeed       = 1.0f;  // this slow for JoustStuckSeconds it backs off towards open ground
constexpr float JoustStuckSeconds     = 1.5f;
constexpr float JoustStuckSmoothing   = 0.5f;  // its speed smoothed over this long for that
constexpr float JoustCurvePerSpeed    = 1.2f;  // a free way is probed as the curve it would ride for this long, and more
constexpr float JoustCurveMore        = 1.1f;
constexpr float JoustFreeSideDegrees  = 30.0f; // within this of its nose it steers straight for the wanted way

// Something solid (not a trigger) in the way of a beast going from 'from' along 'direction' for 'distance' meters, as
// wide as a horse and a margin, rays at most WheelProbeSpacing apart (a lantern passed between rays 0.75 m apart).
// Other characters count (it galloped into the wolves), but not its target nor its own rider (on its back)
bool IsSegmentBlocked(EnemyContext& context, const glm::vec3& from, const glm::vec3& direction, float distance)
{
	EntityManager& entityManager = context.GetEntityManager();
	const glm::vec3 forward = glm::normalize(glm::vec3(direction.x, 0.0f, direction.z));
	const glm::vec3 side = glm::cross(glm::vec3(0.0f, 1.0f, 0.0f), forward);
	const int raysAcross = 2 * static_cast<int>(std::ceil(WheelProbeHalfWidth / WheelProbeSpacing)) + 1;
	for (int probe = 0; probe < 2 * raysAcross; ++probe)
	{
		const float offset = glm::mix(-WheelProbeHalfWidth, WheelProbeHalfWidth, static_cast<float>(probe % raysAcross) / (raysAcross - 1));
		const float height = probe < raysAcross ? WheelProbeLow : WheelProbeHigh;
		std::vector<unsigned int> ignored = { context.GetEntityID(), context.GetTargetID() };
		Ray ray{ from + glm::vec3(0.0f, height, 0.0f) + side * offset, forward };
		RaycastHit hit;
		while (Physics::Raycast(entityManager, ray, distance, SightBlockingLayers, ignored, hit))
		{
			const BoxColliderComponent* box = entityManager.GetComponent<BoxColliderComponent>(hit.entityID);
			const bool isCharacter = entityManager.GetComponent<CharacterControllerComponent>(hit.entityID) != nullptr;
			if ((box && box->isTrigger) || (isCharacter && hit.distance < ProbeOwnRiderMeters))
			{
				ignored.push_back(hit.entityID);
				continue;
			}
			return true;
		}
	}
	return false;
}

// How far ahead of its middle a beast going this fast must see a stone to stop short of it (v^2 / 2a, and its nose)
float GetBrakeMeters(float speed)
{
	return speed * speed / BrakeDeceleration2 + BrakeMargin;
}

bool IsWayBlocked(EnemyContext& context, const glm::vec3& direction, float distance)
{
	return IsSegmentBlocked(context, context.GetPosition(), direction, distance);
}

// ========== Small helpers ==========

// The states are added only to enemies with the component, but a script can switch any enemy to them
const MeleeEnemyComponent& GetSettings(const EnemyContext& context)
{
	static const MeleeEnemyComponent defaultSettings;

	const MeleeEnemyComponent* settings = context.TryGet<MeleeEnemyComponent>();
	return settings ? *settings : defaultSettings;
}

float RandomSide()
{
	return EnemyContext::GetRandomFraction() < 0.5f ? -1.0f : 1.0f;
}

int RandomLightCombo(int maxLightCombo)
{
	const int longest = std::max(maxLightCombo, 1);
	return 1 + static_cast<int>(EnemyContext::GetRandomFraction() * longest) % longest;
}

bool HasLostTarget(const EnemyContext& context)
{
	return !context.HasTarget() || context.GetDistanceToTarget() > GetSettings(context).giveUpDistance;
}

// True when the enemy decides to get out of the way now: of a blow the player just started close by, or of a spell
// about to land. It makes up its mind once about each of them (see MeleeEnemyComponent::dodgeChance)
bool WantsToDodge(EnemyContext& context, bool& outIsFromSpell)
{
	MeleeEnemyComponent* settings = context.TryGet<MeleeEnemyComponent>();
	if (!settings || settings->dodgeChance <= 0.0f || !context.HasTarget() || (!context.HasRoll() && !context.HasBackstep()))
		return false;

	bool isThreatened = false;

	const unsigned int attackNumber = context.GetTargetAttackNumber();
	if (context.IsTargetAttacking() && attackNumber != settings->judgedTargetAttackNumber
		&& context.GetDistanceToTarget() <= settings->dodgeDistance)
	{
		settings->judgedTargetAttackNumber = attackNumber;
		outIsFromSpell = false;
		isThreatened   = true;
	}

	unsigned int projectileNumber = 0;
	if (SpellSystem::TryFindIncomingProjectile(context.GetEntityManager(), context.GetEntityID(), DodgeSpellSeconds, projectileNumber)
		&& projectileNumber != settings->judgedProjectileNumber)
	{
		settings->judgedProjectileNumber = projectileNumber;
		outIsFromSpell = true;
		isThreatened   = true;
	}

	return isThreatened && context.IsDodgeReady() && EnemyContext::GetRandomFraction() < settings->dodgeChance;
}

// True when the enemy raises its guard against a blow the player just started close by (one throw of the dice for
// each blow, see MeleeEnemyComponent::guardChance)
bool WantsToGuard(EnemyContext& context)
{
	MeleeEnemyComponent* settings = context.TryGet<MeleeEnemyComponent>();
	const CharacterActionsComponent* actions = context.TryGet<CharacterActionsComponent>();
	if (!settings || settings->guardChance <= 0.0f || !actions || actions->blockAnimation.empty() || !context.HasTarget()
		|| context.IsBusy())
		return false;

	const unsigned int attackNumber = context.GetTargetAttackNumber();
	if (!context.IsTargetAttacking() || attackNumber == settings->judgedGuardAttackNumber
		|| context.GetDistanceToTarget() > settings->dodgeDistance)
		return false;

	settings->judgedGuardAttackNumber = attackNumber;
	return EnemyContext::GetRandomFraction() < settings->guardChance;
}

// ========== The states ==========

// Near enough to its home to kneel there (see EnemyComponent::startsResting)
constexpr float RestAtHomeDistance = 1.0f;

// Noticing over time (see EnemyComponent::noticeSeconds): from this awareness it turns to look; how much faster it grows
// at the nearest and at the edge of sight; how long the "!" shows; how long out of sight before it starts to forget
constexpr float SuspiciousAwareness = 0.35f;
constexpr float NoticeNearFactor    = 1.6f;
constexpr float NoticeFarFactor     = 0.3f;
constexpr float AlertMarkSeconds    = 1.2f;
constexpr float ForgetDelaySeconds  = 1.0f;
// A crouched player is noticed this much slower (and not heard at all, see IsSneakingBehind)
constexpr float CrouchedNoticeFactor  = 0.4f;
// Suspicious it turns to look only after a beat, and slowly (degrees a second) - a sudden snap gave away a king behind it
constexpr float LookAfterSuspiciousSeconds = 0.4f;
constexpr float UnawareTurnSpeed           = 150.0f;
// A crouched player creeping (moving) this near behind it is heard a little, its awareness growing this much a second
constexpr float CreepHeardDistance  = 1.5f;
constexpr float CreepAwarenessRate  = 0.12f;
constexpr float CreepingSpeed       = 0.3f;
// Seen crouching this near in front it notices him within about this many seconds anyway
constexpr float CloseCrouchDistance = 2.5f;
constexpr float CloseCrouchSeconds  = 0.6f;
// Noticing the player it calls out: unaware neighbours this near, in its sight and on its floor, grow suspicious
// (this aware) and turn to look - they fight once they see him themselves (the QA of the call: woken through a wall,
// a cultist chased into it for 20 s, and the nave's separate fights merged into one)
constexpr float AlarmDistance     = 9.0f;
constexpr float AlarmFloorHeight  = 2.0f;
constexpr float AlarmedAwareness  = 0.6f;
constexpr float AlarmEyeHeight    = 1.5f;
// A patrolling enemy has reached its point this near
constexpr float PatrolArrivedDistance = 0.7f;

class WatchState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.Stop();
		context.LookAtTarget(false);
		hasTriedRest = false;
		isLooking = false;
		unseenSeconds = 0.0f;
		suspiciousSeconds = 0.0f;
		context.GetEnemy().awareness = 0.0f;
		context.SetTurnSpeedLimit(UnawareTurnSpeed);
	}

	void Exit(EnemyContext& context) override
	{
		context.SetTurnSpeedLimit(0.0f);
	}

	std::string Update(EnemyContext& context) override
	{
		EnemyComponent& enemy = context.GetEnemy();
		// Struck unaware: it does not turn on the player in the middle of the deathblow
		const CharacterActionsComponent* striker = context.GetEntityManager().GetComponent<CharacterActionsComponent>(context.GetTargetID());
		if (striker && striker->isStealthAttack && striker->riposteTargetID == context.GetEntityID())
		{
			// ... and one too strong to die of it staggers, then turns on him (the QA: a golem that lived through it
			// snapped round in one frame and struck the king still in his blow)
			if (striker->actionProgress < striker->GetHitWindowMiddle())
			{
				context.Stop();
				return "";
			}
			CharacterActionsSystem::PlayHitReaction(context.GetEntityManager(), context.GetEntityID(), true);
			return Notice(context, enemy, true);
		}
		// A neighbour called out: suspicious at once, it turns to look (one kneeling stays down, but wakes sooner)
		if (enemy.isAlarmed)
		{
			enemy.isAlarmed = false;
			enemy.awareness = glm::max(enemy.awareness, AlarmedAwareness);
			if (!enemy.isResting && !isLooking)
			{
				isLooking = true;
				suspiciousSeconds = LookAfterSuspiciousSeconds;
				context.LookAtTarget(true);
			}
		}
		Patrol(context, enemy);
		// Busy at its home: down to its rest once it stands there (a moment in, when the animations are ready)
		if (enemy.startsResting && !enemy.isAlly && !hasTriedRest && context.GetSecondsInState() > 0.1f
			&& context.GetDistanceToHome() < RestAtHomeDistance)
		{
			hasTriedRest = true;
			CharacterActionsSystem::PlayRest(context.GetEntityManager(), context.GetEntityID());
			enemy.isResting = true;
		}
		// An ally with nobody to fight follows the player (its home moves with him, see EnemySystem)
		if (enemy.isAlly && (!context.HasTarget() || !context.CanSeeTarget()) && context.GetDistanceToHome() > AllyFollowDistance)
			return ReturnHome;
		// A crouched player behind it is heard only creeping very near, and slowly
		if (IsSneakingBehind(context, enemy))
		{
			if (!IsCreepingNear(context))
			{
				Forget(context, enemy);
				return "";
			}
			unseenSeconds = 0.0f;
			enemy.awareness = glm::min(enemy.awareness + context.GetDeltaTime() * CreepAwarenessRate, 1.0f);
			StartLookingWhenSuspicious(context, enemy);
			return enemy.awareness >= 1.0f ? Notice(context, enemy, true) : "";
		}
		// Kneeling it notices less: the player must come nearer
		const bool isSeen = context.CanSeeTarget() && !(enemy.isResting
			&& context.GetDistanceToTarget() > glm::max(enemy.sightDistance * enemy.restSightFactor, enemy.hearingDistance));
		if (!isSeen)
		{
			Forget(context, enemy);
			return "";
		}
		if (!IsAwareEnough(context, enemy))
			return "";
		return Notice(context, enemy, true);
	}

private:
	// It has noticed the player: the "!", up from its rest, a shout that calls its unaware neighbours ('callsOut'), the fight
	std::string Notice(EnemyContext& context, EnemyComponent& enemy, bool callsOut)
	{
		enemy.awareness = 1.0f;
		enemy.alertMarkSeconds = enemy.noticeSeconds > 0.0f ? AlertMarkSeconds : 0.0f;

		// It has seen the player: up from its rest, a shout
		if (enemy.isResting)
		{
			enemy.isResting = false;
			CharacterActionsSystem::StandUp(context.GetEntityManager(), context.GetEntityID());
		}
		CharacterSoundsSystem::PlayVoice(context.GetEntityManager(), context.GetEntityID(), &CharacterSoundsComponent::alertVoice);
		if (callsOut && enemy.noticeSeconds > 0.0f && !enemy.isAlly)
			CallOut(context);
		return Chase;
	}

	// Unaware neighbours near enough to hear the shout (not across the world: no chain of calls) join the fight
	void CallOut(EnemyContext& context)
	{
		EntityManager& entityManager = context.GetEntityManager();
		for (EnemyComponent& other : entityManager.GetAllComponents<EnemyComponent>())
		{
			const unsigned int otherID = entityManager.GetEntityIDForComponent(other);
			if (otherID == context.GetEntityID() || other.isAlly || other.isDormant || other.noticeSeconds <= 0.0f
				|| other.awareness >= 1.0f || !other.stateMachine || other.stateMachine->GetCurrentStateName() != EnemyStateNames::Idle)
				continue;
			const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(otherID);
			const HealthComponent*    health    = entityManager.GetComponent<HealthComponent>(otherID);
			if (!transform || (health && health->isDead))
				continue;
			const glm::vec3 apart = transform->position - context.GetPosition();
			if (glm::length(glm::vec2(apart.x, apart.z)) > AlarmDistance || std::abs(apart.y) > AlarmFloorHeight)
				continue;
			const glm::vec3 up(0.0f, AlarmEyeHeight, 0.0f);
			RaycastHit hit;
			if (!IsLineOfSightBlocked(entityManager, context.GetPosition() + up, transform->position + up, context.GetEntityID(), otherID, hit))
				other.isAlarmed = true;
		}
	}

	// The player crouches near behind it and moves (a creep is heard; standing still he is not)
	bool IsCreepingNear(EnemyContext& context) const
	{
		if (context.GetDistanceToTarget() > CreepHeardDistance)
			return false;
		const PhysicsBodyComponent* body = context.GetEntityManager().GetComponent<PhysicsBodyComponent>(context.GetTargetID());
		return body && glm::length(glm::vec2(body->velocity.x, body->velocity.z)) > CreepingSpeed;
	}

	// Unaware it walks its patrol (a pause at each point); suspicious, resting or without a patrol it stands
	void Patrol(EnemyContext& context, EnemyComponent& enemy)
	{
		if (enemy.patrolPoints.empty() || enemy.isAlly || enemy.isResting || isLooking)
		{
			context.Stop();
			return;
		}
		const int pointCount = static_cast<int>(enemy.patrolPoints.size()) + 1;
		enemy.patrolIndex = enemy.patrolIndex % pointCount;
		const glm::vec3 point = enemy.patrolIndex == 0 ? enemy.homePosition : enemy.patrolPoints[enemy.patrolIndex - 1];
		const glm::vec3 apart = point - context.GetPosition();
		if (glm::length(glm::vec2(apart.x, apart.z)) > PatrolArrivedDistance)
		{
			pausedSeconds = 0.0f;
			context.MoveTowards(point, false);
			return;
		}
		context.Stop();
		pausedSeconds += context.GetDeltaTime();
		if (pausedSeconds >= enemy.patrolPauseSeconds)
		{
			pausedSeconds = 0.0f;
			enemy.patrolIndex = (enemy.patrolIndex + 1) % pointCount;
		}
	}

	// A crouched player out of its sight makes no noise: it does not know he is there, however near (the review of the
	// stealth deathblow: heard from behind, the victim snapped round to face the king before the blow)
	bool IsSneakingBehind(EnemyContext& context, const EnemyComponent& enemy) const
	{
		if (enemy.noticeSeconds <= 0.0f || enemy.isAlly || context.IsTargetInSight())
			return false;
		const CharacterControllerComponent* target = context.GetEntityManager().GetComponent<CharacterControllerComponent>(context.GetTargetID());
		return target && target->isCrouching;
	}

	// Seen this frame: true once the awareness is full (at once for an enemy without a 'noticeSeconds' or an ally)
	bool IsAwareEnough(EnemyContext& context, EnemyComponent& enemy)
	{
		unseenSeconds = 0.0f;
		if (enemy.noticeSeconds <= 0.0f || enemy.isAlly)
			return true;
		const float distance = context.GetDistanceToTarget();
		const CharacterControllerComponent* target = context.GetEntityManager().GetComponent<CharacterControllerComponent>(context.GetTargetID());
		const bool isCrouched = target && target->isCrouching;
		// Heard at once when near - a crouched one is only seen, and slower (see IsSneakingBehind)
		if (!isCrouched && distance <= enemy.hearingDistance)
			return true;
		float nearness = glm::clamp(NoticeNearFactor - distance / glm::max(enemy.sightDistance, 0.1f), NoticeFarFactor, NoticeNearFactor);
		float rate = nearness / enemy.noticeSeconds;
		if (isCrouched)
		{
			rate *= CrouchedNoticeFactor;
			// ... but not one crouching right before its eyes
			if (distance <= CloseCrouchDistance)
				rate = glm::max(rate, 1.0f / CloseCrouchSeconds);
		}
		enemy.awareness = glm::min(enemy.awareness + context.GetDeltaTime() * rate, 1.0f);
		StartLookingWhenSuspicious(context, enemy);
		return enemy.awareness >= 1.0f;
	}

	// Suspicious: after a beat it turns to look where it saw something (a kneeling one stays down until it is sure)
	void StartLookingWhenSuspicious(EnemyContext& context, const EnemyComponent& enemy)
	{
		suspiciousSeconds = enemy.awareness >= SuspiciousAwareness ? suspiciousSeconds + context.GetDeltaTime() : 0.0f;
		if (suspiciousSeconds >= LookAfterSuspiciousSeconds && !isLooking && !enemy.isResting)
		{
			isLooking = true;
			context.LookAtTarget(true);
		}
	}

	// Out of sight: after a moment the awareness falls back, and below suspicion it stops looking
	void Forget(EnemyContext& context, EnemyComponent& enemy)
	{
		unseenSeconds += context.GetDeltaTime();
		if (unseenSeconds < ForgetDelaySeconds || enemy.awareness <= 0.0f)
			return;
		enemy.awareness = glm::max(enemy.awareness - context.GetDeltaTime() / glm::max(enemy.forgetSeconds, 0.1f), 0.0f);
		if (isLooking && enemy.awareness < SuspiciousAwareness)
		{
			isLooking = false;
			context.LookAtTarget(false);
		}
	}

	bool  hasTriedRest = false;
	bool  isLooking = false;
	float unseenSeconds = 0.0f;
	float pausedSeconds = 0.0f;
	float suspiciousSeconds = 0.0f;
};

// One dodge: a roll to a side (it passes through what was coming) or a backstep, then straight back to the fight
class EvadeState : public EnemyState
{
public:
	// What the dodge that is about to start gets away from (set by the state that decided to dodge)
	inline static bool isNextFromSpell = false;

	void Enter(EnemyContext& context) override
	{
		const float sideRollChance = isNextFromSpell ? SideRollChanceFromSpell : SideRollChanceFromBlow;
		const bool  rollsAside     = context.HasRoll() && (!context.HasBackstep() || EnemyContext::GetRandomFraction() < sideRollChance);

		glm::vec3 direction(0.0f);
		if (rollsAside)
		{
			const glm::vec3 toTarget = GameplayMath::GetHorizontalDirectionOrDefault(context.GetTargetPosition() - context.GetPosition());
			direction = glm::cross(toTarget, GameplayMath::WorldUp) * RandomSide();
		}

		context.Dodge(direction);
		hasAsked = false;
	}

	std::string Update(EnemyContext& context) override
	{
		// The frame the dodge was asked for its direction stays "held", then the enemy lets go of it
		if (!hasAsked)
		{
			hasAsked = true;
			return "";
		}

		context.Stop();

		if (context.IsBusy() || context.GetSecondsInState() < AttackStartGraceSeconds)
			return "";

		context.StartDodgeCooldown(GetSettings(context).dodgeCooldownSeconds);
		return Chase;
	}

private:
	bool hasAsked = false;
};

// The block held up against the player's blows, the enemy facing it; then straight back in with a blow of its own
class GuardState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.Stop();
		context.LookAtTarget(true);
	}

	std::string Update(EnemyContext& context) override
	{
		context.Stop();
		if (context.GetSecondsInState() < GetSettings(context).guardSeconds)
		{
			context.RequestAction(CharacterAction::Block);
			return "";
		}
		if (context.IsBusy())
			return "";
		return Chase;
	}
};

class ChaseState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.LookAtTarget(true);
		StartPhase(false); // (a rider rides out first: after a pass, or met close)
	}

	std::string Update(EnemyContext& context) override
	{
		if (HasLostTarget(context))
			return ReturnHome;

		const MeleeEnemyComponent& settings = GetSettings(context);
		const float distance = context.GetDistanceToTarget();

		// A rider's mount: it comes again from far enough for a charge, riding off first when the player is too close
		if (settings.chargePassSide > 0.0f)
			return UpdateRider(context, settings, distance);

		if (WantsToDodge(context, EvadeState::isNextFromSpell))
			return Evade;
		if (WantsToGuard(context))
			return Guard;

		if (distance > settings.attackDistance && distance <= settings.leapAttackDistance && context.IsAttackReady())
			return Leap;

		// A caster keeps a player at a distance under fire instead of only walking up to it
		if (context.IsAttackReady() && context.CanSeeTarget()
			&& SpellSystem::HasSpellReady(context.GetEntityManager(), context.GetEntityID(), distance))
			return Cast;

		// Too close for its blows: it steps back, still facing the target, before it swings
		if (settings.minAttackDistance > 0.0f && distance < settings.minAttackDistance && context.IsAttackReady())
		{
			glm::vec3 away = context.GetPosition() - context.GetTargetPosition();
			away.y = 0.0f;
			if (glm::length(away) > 1e-3f)
			{
				context.MoveTowards(context.GetPosition() + glm::normalize(away) * 2.0f, false);
				return "";
			}
		}

		// Once stopped it stands a moment before it walks again, unless the target is well away (at the edge of its
		// reach it switched walk - stand - walk four times a second, the body bobbing between the two: the review of
		// the moves in a fight, 2026-12-04)
		stoodSeconds = context.IsMoving() ? 0.0f : stoodSeconds + context.GetDeltaTime();
		const bool mayWalk = context.IsMoving() || stoodSeconds >= LeastStandSeconds
			|| distance > settings.attackDistance + StopMargin + FarEnoughToWalk;
		const float walkUntil = context.IsMoving() ? settings.attackDistance : settings.attackDistance + StopMargin;
		if (distance > walkUntil && mayWalk)
		{
			const float runFrom = context.IsRunning() ? settings.runDistance - RunMargin : settings.runDistance;
			context.MoveTowards(context.GetTargetPosition(), distance > runFrom);
			return "";
		}

		context.Stop();
		return context.IsAttackReady() && distance <= walkUntil ? Attack : "";
	}

private:
	std::string UpdateRider(EnemyContext& context, const MeleeEnemyComponent& settings, float distance)
	{
		context.LookAtTarget(false);
		const CharacterControllerComponent* steering = context.TryGet<CharacterControllerComponent>();
		if (steering && steering->turnRadius > 0.0f)
			return UpdateJoust(context, settings, distance, *steering);
		if (distance >= settings.chargeFromDistance && context.IsAttackReady())
			return Charge;
		// Until the next charge it wheels round the player at a gallop, a little outside the charge's start (stopped,
		// it walked at gallop speed and pivoted on the spot - the review of the horseman)
		glm::vec3 fromTarget = context.GetPosition() - context.GetTargetPosition();
		fromTarget.y = 0.0f;
		fromTarget = glm::length(fromTarget) > 1e-3f ? glm::normalize(fromTarget) : glm::vec3(0.0f, 0.0f, 1.0f);
		const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
		const glm::vec3 velocity = body ? glm::vec3(body->velocity.x, 0.0f, body->velocity.z) : glm::vec3(0.0f);
		const glm::vec3 around = glm::cross(glm::vec3(0.0f, 1.0f, 0.0f), fromTarget);
		if (glm::length(velocity) > 0.5f)
			wheelSide = glm::dot(velocity, around) >= 0.0f ? 1.0f : -1.0f;
		const float angle = glm::radians(WheelLeadDegrees) * wheelSide;
		const glm::vec3 ahead = fromTarget * std::cos(angle) + around * std::sin(angle);
		context.MoveTowards(context.GetTargetPosition() + ahead * (settings.chargeFromDistance + WheelBeyondCharge), true);
		return "";
	}

	// A beast that turns in a circle jousts: after a pass it rides on out, past the charge's start and two turning
	// circles beyond, then turns about in one U-turn and charges once its nose is on the player (the horseman's review,
	// round 4: wheeling round him sideways, it turned in too close, feinted and never charged a king who walked to it).
	// Its way is probed along the curve it will ride; a stone or a fire in it sends it the freest way round, held a moment
	std::string UpdateJoust(EnemyContext& context, const MeleeEnemyComponent& settings, float distance,
		const CharacterControllerComponent& steering)
	{
		const float deltaTime = context.GetDeltaTime();
		phaseSeconds       += deltaTime;
		sinceChargeSeconds += deltaTime;
		avoidSecondsLeft    = glm::max(avoidSecondsLeft - deltaTime, 0.0f);

		const TransformComponent* transform = context.TryGet<TransformComponent>();
		const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
		const glm::vec3 nose = transform ? GameplayMath::GetDirectionFromYawAndPitch(transform->rotation.y - steering.facingOffsetDegrees, 0.0f)
		                                 : glm::vec3(0.0f, 0.0f, -1.0f);
		const float speed = body ? glm::length(glm::vec2(body->velocity.x, body->velocity.z)) : 0.0f;
		const float noseYaw = transform ? transform->rotation.y : 0.0f;
		const float turnRate = hasNoseYaw && deltaTime > 0.0f ? std::abs(GameplayMath::WrapDegrees(noseYaw - lastNoseYaw)) / deltaTime : 0.0f;
		lastNoseYaw = noseYaw;
		hasNoseYaw  = true;
		glm::vec3 toTarget = context.GetTargetPosition() - context.GetPosition();
		toTarget.y = 0.0f;
		const glm::vec3 toTargetDirection = glm::length(toTarget) > 1e-3f ? glm::normalize(toTarget) : nose;
		// (a player closing on it, at it while it turns about: round 12, a king fighting it walked into every U-turn and
		// got no charge in 45 s - it rides out the farther, by what he closes while it turns)
		float closing = 0.0f;
		if (const PhysicsBodyComponent* targetBody = context.GetEntityManager().GetComponent<PhysicsBodyComponent>(context.GetTargetID()))
			closing = -glm::dot(glm::vec3(targetBody->velocity.x, 0.0f, targetBody->velocity.z), toTargetDirection);
		const float outDistance = settings.chargeFromDistance + JoustOutPerRadius * steering.turnRadius
			+ glm::clamp(closing, 0.0f, JoustCloseOutSpeed) * JoustCloseOutSeconds;
		// (closer, a charge still turning in passed him too wide and the blade fell short: 10 of 13 missed - round 8)
		const float chargeLeast = glm::max(settings.chargeFromDistance * ChargeAlignedFrom, JoustChargeLeast);
		const float curveMeters = glm::max(speed, steering.walkSpeed) * JoustCurvePerSpeed + JoustCurveMore;

		// Stood still (wedged among stones, a pack in its way): it backs off towards open ground
		// (round 17's lead check: pinned at its fence with a king at its flank, it pivoted left-right on the spot for 15 s -
		// its speed flickered over JoustStuckSpeed and a new way round was taken every moment: the speed is smoothed, and
		// stuck twice as long it backs off whatever way it holds)
		smoothSpeed += (speed - smoothSpeed) * glm::min(deltaTime / JoustStuckSmoothing, 1.0f);
		stuckSeconds = smoothSpeed < JoustStuckSpeed ? stuckSeconds + deltaTime : 0.0f;
		if (stuckSeconds > JoustStuckSeconds && (avoidSecondsLeft <= 0.0f || stuckSeconds > 2.0f * JoustStuckSeconds))
		{
			const glm::vec3 back = glm::rotate(glm::quat(glm::vec3(0.0f, glm::radians(160.0f), 0.0f)), nose);
			avoidDirection   = ChooseFreeWay(context, nose, back, curveMeters, steering.turnRadius, false);
			avoidSecondsLeft = JoustStuckSeconds;
			stuckSeconds     = 0.0f;
			StartPhase(false);
		}

		// (round 9: taking free ways off a stone cluster it rode on away from the king for good - far too long, it turns in
		// and its avoid way is dropped)
		// (round 10: from outDistance + 2R after 3 s, its east loops still left the king's 32 m lock for 9 s)
		// (round 11: from outDistance + R it still looped out to 36 m through the stone pockets for 5-7 s: the clock runs
		// from the out distance, and with the player well behind its nose out there it turns in at once)
		const float offNoseNow = std::abs(GameplayMath::WrapDegrees(GameplayMath::GetYawToFace(toTarget) - GameplayMath::GetYawToFace(nose)));
		// Back from a charge: it rides on out, turning away from his side (round 13: still turning in, a charge ended
		// short of him turned back into him at 0.9 m; round 14: the ride-out started with the charge, its clock ran
		// through the pass and it circled a standing king for 12-17 s)
		if (hasCharged)
		{
			hasCharged = false;
			if (distance < outDistance)
			{
				StartPhase(false);
				avoidSecondsLeft = 0.0f;
				turnSide    = glm::cross(nose, toTargetDirection).y >= 0.0f ? -1.0f : 1.0f;
				hasTurnSide = true;
				keepsTurnSideSeconds = JoustAvoidHoldSeconds;
			}
		}
		farSeconds = distance > outDistance ? farSeconds + deltaTime : 0.0f;
		if (farSeconds > JoustFarSeconds || (distance > outDistance && offNoseNow > JoustFarBehindDegrees && !isTurningIn))
		{
			farSeconds       = 0.0f;
			avoidSecondsLeft = 0.0f;
			// (round 17: a 'line blocked' give-up beyond outDistance turned in again the same frame - it galloped on at
			// him giving up every frame down to 12 m, then turned away: a give-up rides out a moment first)
			if (!isTurningIn && phaseSeconds >= outLeastSeconds)
				StartPhase(true);
		}

		glm::vec3 wanted = nose;
		if (isTurningIn)
		{
			wanted = toTargetDirection;
			const bool isLate = sinceChargeSeconds > JoustLateSeconds;
			// (round 12: late charges from 7.5-11 m at 42 deg off its nose curved into the king and stopped dead on him:
			// the rougher aim only from JoustLateFromMeters out)
			// (a closing king walks into its U-turn and stands ~2R to its side when it comes round: the rougher aim for him
			// too - round 12's kill12b got no charge in 85 s; a mount now goes round a fighter in its way, KeepOffFighters)
			// (round 17: converging slowly, it came to its least distance 20-30 deg off and gave up 'too near': ready,
			// the last JoustNearAlignMeters before it allow JoustNearAlignDegrees)
			const float alignLimit = (isLate || closing > JoustClosingSpeed) && distance >= JoustLateFromMeters
				? JoustLateAlignDegrees
				: context.IsAttackReady() && distance < chargeLeast + JoustNearAlignMeters ? JoustNearAlignDegrees : ChargeAlignDegrees;
			// (round 11: a king walking in at it got 0-3 charges in 39 s - each turn-in fell under the abort distance as he
			// closed: closing on it, he can be charged from nearer, and the charge leads him)
			// (round 12: only with its nose on him - turning in at a closing king from wider, it came within 2 m uncharged)
			const bool isAlignedNow = closing > JoustClosingSpeed && glm::degrees(std::acos(glm::clamp(glm::dot(nose, toTargetDirection), -1.0f, 1.0f))) <= ChargeAlignDegrees;
			const float leastNow = isAlignedNow ? glm::min(chargeLeast, JoustCloseChargeLeast) : chargeLeast;
			const float carry = isLate ? JoustLateCarryMeters : JoustCarryMeters;
			const float offNose = std::abs(GameplayMath::WrapDegrees(GameplayMath::GetYawToFace(toTarget) - GameplayMath::GetYawToFace(nose)));
			// (round 11: a king fighting it got no charge in 39 s - aligned, its charge line free, it still held a way
			// round some stone off its curve and passed him by: the free line is what the charge rides, so it charges)
			if (context.IsAttackReady() && distance >= leastNow && offNose <= alignLimit
			    && FindFreeChargeSide(context, settings, distance, carry) != 0.0f)
			{
				sinceChargeSeconds = 0.0f;
				hasCharged = true;
				return Charge;
			}
			// (too close turning about, or the charge not ready: it rides out again - never sideways round him, and
			// never on through him without a charge)
			// (a turn-in that cannot charge - not ready, a stone on the line, well off its nose - is given up while still
			// JoustAbortMeters out: given up at the charge's least distance, it grazed the king in a dry pass - round 7)
			// (round 16: ready only 0.5 s after it gave up at 12 m, every second loop was wasted - a charge that will be
			// ready before it comes within its least distance counts as ready here)
			const float readyIn = context.GetEnemy().attackCooldownLeft;
			const bool isReadySoon = readyIn <= glm::max(distance - chargeLeast, 0.0f) / glm::max(speed, 1.0f);
			const bool isLineFree = FindFreeChargeSide(context, settings, distance, carry) != 0.0f;
			// (round 16: with him 45-60 deg off at 12 m it turned away and came round again - 15-17 s orbits: it wheels
			// round to him instead, while a wheel is left in this turn-in)
			const float wheelLeast = JoustCloseChargeLeast + JoustWheelMargin;
			wheelsToAim = isReadySoon && isLineFree && offNose > JoustLateAlignDegrees && offNose <= JoustWheelAimDegrees
				&& distance > wheelLeast && wheelSeconds < JoustWheelMostSeconds;
			const bool canCharge = isReadySoon && isLineFree && (offNose <= JoustLateAlignDegrees || wheelsToAim);
			// (round 9: its nose on him and the charge not ready, given up at 12 m the ride-out turned towards his side
			// and grazed him at 2.7 m: it gives up a turning circle sooner and turns away from his side)
			const bool isNoseOnHim = offNose <= JoustFreeSideDegrees;
			const float abortMeters = JoustAbortMeters + (isNoseOnHim ? steering.turnRadius : 0.0f);
			// (round 12: not given up under a closing king, it galloped past him at 1.7 m and pivoted 1.9 m from him)
			// (wheeling round at a walk, it holds on until a closing king is this near: given up at 12 m, 21 of 72 wheels
			// ended with its tail turned and a gallop off - round 14)
			// (round 15: only a wheel that can charge - ready, a free line - holds on: one that could not swept its nose
			// across him and galloped on through him at 0.85-1.0 m; it gives up at the abort distance, turning away)
			const bool wheelCanCharge = isWheeling && isReadySoon && isLineFree;
			// (round 16: a gallop turn-in whose nose never came onto him ran on below 8 m and through a fighting king at
			// 0.86 m: its turning circle over the next second is foreseen, and one that passes within JoustForeseeMeters
			// of him gives it up)
			const float sideToHim = glm::cross(nose, toTarget).y >= 0.0f ? 1.0f : -1.0f;
			const bool isCurvingIntoHim = !isWheeling && distance < chargeLeast + JoustWheelMargin
				&& ForeseenLeast(context, nose, speed, steering.turnRadius, sideToHim) < JoustForeseeMeters;
			const char* reason = distance < (wheelCanCharge ? wheelLeast : leastNow) ? "too near"
				: !canCharge && distance < (wheelCanCharge ? wheelLeast : abortMeters)
					? (!isReadySoon ? "not ready" : !isLineFree ? "line blocked" : "off its nose")
				: isCurvingIntoHim ? "curving into him" : nullptr;
			if (reason)
			{
				if (CombatLog::IsOn())
					CombatLog::Event("joust give-up " + std::string(reason) + " d " + std::to_string(distance).substr(0, 5)
						+ " off " + std::to_string(static_cast<int>(offNose)));
				// (its way round a stone was chosen turning in, to bring it nearer him: kept, the ride-out walked on into
				// him, 1-1.6 m off his nose by the bonfire and the SW stones - round 12's lead check)
				StartPhase(false);
				avoidSecondsLeft = 0.0f;
				outLeastSeconds  = JoustGiveUpOutSeconds;
				if (isNoseOnHim || isWheeling || isCurvingIntoHim)
				{
					turnSide    = glm::cross(nose, toTargetDirection).y >= 0.0f ? -1.0f : 1.0f;
					hasTurnSide = true;
					keepsTurnSideSeconds = JoustAvoidHoldSeconds * 2.0f;
				}
			}
		}
		if (!isTurningIn)
		{
			// (out along its nose, bending away from him - hard while its line would pass close by him)
			const glm::vec3 away = -toTargetDirection;
			const float ahead = glm::dot(toTarget, nose);
			const float across = glm::length(toTarget - nose * ahead);
			const float bend = ahead > 0.0f && across < JoustKeepClearMeters ? 3.0f : JoustOutBend;
			wanted = glm::normalize(nose + away * bend);
			// (out far enough it turns about whether its charge is ready or not: waiting, its U-turn's far end went
			// 25 m out and broke the player's lock - round 6)
			// (round 17: turned in by the 5 s cap 3.2-3.8 m from him, it gave up 'too near' at once)
			if (phaseSeconds >= outLeastSeconds
				&& (distance >= outDistance || (phaseSeconds >= JoustOutMostSeconds && distance >= chargeLeast)))
				StartPhase(true);
		}

		// (it keeps to its own ground: far from home its way bends homewards, turning in and taking a free way too -
		// the far ends that strayed came there, not riding out)
		// (round 9: the pull starts as a ramp from JoustHomeRamp; turning in at a player who left its ground, it follows
		// him - pulled home, it rode away from a king walking off and was gone for 53 s)
		const glm::vec3 home = context.GetEnemy().homePosition;
		glm::vec3 toHome = home - context.GetPosition();
		toHome.y = 0.0f;
		glm::vec3 targetFromHome = context.GetTargetPosition() - home;
		targetFromHome.y = 0.0f;
		const bool isLeashed = !isTurningIn || glm::length(targetFromHome) < JoustHomeLeash;
		const float homePull = glm::clamp((glm::length(toHome) - JoustHomeRamp) / (JoustHomeLeash - JoustHomeRamp), 0.0f, 1.0f) * 2.0f;
		if (isLeashed && homePull > 0.0f)
			wanted = glm::normalize(glm::normalize(toHome) * homePull + wanted);
		wayHome         = home;
		wayHomeLimit    = isLeashed ? JoustHomeLeash : 1e9f;
		wayFenceLimit   = isLeashed ? JoustFenceMeters : 1e9f;
		wayTargetLimit  = outDistance + steering.turnRadius;
		wayPrefersTarget = isTurningIn || distance > outDistance;

		// The way it will ride, probed along its curve: blocked, it takes the nearest free way, held a moment (no
		// left-right dither) unless that way is found blocked too
		// (nearly standing it pivots on the spot, so its ways are straight lines from there: every curve started forward,
		// into the stone, and its back-off way was cancelled the frame after - round 6)
		const float probeRadius = speed < JoustStuckSpeed ? 0.0f : steering.turnRadius;
		if (avoidSecondsLeft > 0.0f && IsCurveBlocked(context, nose, avoidDirection, curveMeters, probeRadius))
			avoidSecondsLeft = 0.0f;
		if (avoidSecondsLeft > 0.0f)
			wanted = avoidDirection;
		else if (IsCurveBlocked(context, nose, wanted, curveMeters, probeRadius))
		{
			avoidDirection   = ChooseFreeWay(context, nose, wanted, curveMeters, probeRadius, true);
			avoidSecondsLeft = JoustAvoidHoldSeconds;
			wanted = avoidDirection;
		}

		// (a stone within its braking distance ahead: it reins in and turns away on the spot - galloping round its
		// circle it would ride on in)
		const bool isClose = IsWayBlocked(context, nose, GetBrakeMeters(speed));
		// Never asked to turn more than JoustMostTurnDegrees off its nose at once: it gallops round its circle (asked
		// to turn about, a beast all but stops - a U-turn at the far end stood it still and pivoting for 4 s). Always,
		// by a stone too: asked to turn straight about there, the turn's side flipped with every frame (round 6)
		// (round 17: a ride-out kept the side it was sent to turn after a give-up, and with him ahead of it that side went
		// round into him: once the side is no longer forced, riding out never keeps turning towards a player ahead)
		// (round 18: flipped at any distance at the 90 deg line it twitched on the spot and snaked at a gallop - only
		// near him, inside its out distance, under JoustFlipDegrees and with its circle on that side truly coming near him;
		// the side it flips to is then held)
		if (!isTurningIn && hasTurnSide && keepsTurnSideSeconds <= 0.0f && offNoseNow < JoustFlipDegrees
			&& distance < glm::min(JoustAbortMeters, outDistance)
			&& (glm::cross(nose, toTarget).y >= 0.0f ? 1.0f : -1.0f) == turnSide
			&& ForeseenLeast(context, nose, speed, steering.turnRadius, turnSide) < JoustFlipLeastMeters)
		{
			turnSide = -turnSide;
			keepsTurnSideSeconds = JoustAvoidHoldSeconds;
		}
		wanted = LimitTurn(context, nose, wanted);
		// (round 17: riding out on a side kept from before, it turned the long way round at 70 deg/s and swept past a
		// fighting king at 1.84 m, 7 m/s - its circle on the side it turns is foreseen, and one passing near him is swerved
		// off to the side that keeps clearest of him, held a moment)
		if (!isTurningIn && distance < JoustAbortMeters && speed > JoustSwerveSpeed)
		{
			const bool isTurning = std::acos(glm::clamp(glm::dot(nose, wanted), -1.0f, 1.0f)) > glm::radians(5.0f);
			const float sideNow = isTurning ? (glm::cross(nose, wanted).y >= 0.0f ? 1.0f : -1.0f) : 0.0f;
			const float leastNow = ForeseenLeast(context, nose, speed, steering.turnRadius, sideNow);
			if (leastNow < JoustForeseeMeters)
			{
				// (a free way preferred; with none free - the probe meets the player himself - the clearest of him)
				float bestSide = 0.0f;
				float bestLeast = leastNow;
				bool isBestFree = false;
				for (const float side : { 1.0f, -1.0f })
				{
					const float least = ForeseenLeast(context, nose, speed, steering.turnRadius, side);
					const glm::vec3 way = glm::rotate(glm::quat(glm::vec3(0.0f, glm::radians(JoustMostTurnDegrees) * side, 0.0f)), nose);
					const bool isFree = !IsCurveBlocked(context, nose, way, curveMeters, probeRadius);
					if (least > leastNow && ((isFree && !isBestFree) || (isFree == isBestFree && least > bestLeast)))
					{
						bestSide   = side;
						bestLeast  = least;
						isBestFree = isFree;
					}
				}
				if (bestSide != 0.0f && bestSide != sideNow)
				{
					if (CombatLog::IsOn())
						CombatLog::Event("joust swerve d " + std::to_string(distance).substr(0, 5) + " least "
							+ std::to_string(leastNow).substr(0, 4) + " to " + std::to_string(bestLeast).substr(0, 4));
					turnSide    = bestSide;
					hasTurnSide = true;
					keepsTurnSideSeconds = JoustAvoidHoldSeconds;
					avoidSecondsLeft = 0.0f;
					wanted = glm::normalize(glm::rotate(glm::quat(glm::vec3(0.0f, glm::radians(JoustMostTurnDegrees) * bestSide, 0.0f)), nose));
				}
			}
		}
		// (turning in at a player closing on it with him well off its nose, it reins in and wheels round at a walk:
		// galloping round its circle, a king walking at it drifted off its nose as fast as it turned - his bearing fell
		// 45 deg a second, never under 20 deg, and a fighting king got 0-1 charges in 39 s - round 13's lead check)
		// (once wheeling it goes on until its nose is on him: stopped at 45 deg it galloped on round its circle and he
		// drifted off its nose again)
		// (round 15: a turn-in going round him for JoustWheelAfterSeconds wheels too, closing or not - galloping round
		// a standing king it orbited him 1.5 laps, 15 s, after the first blow - for at most JoustWheelMostSeconds)
		const bool isGoingRound = isTurningIn && phaseSeconds > JoustWheelAfterSeconds && distance < JoustWheelWithin;
		const bool mayWheel = isTurningIn && offNoseNow > ChargeAlignDegrees && distance > JoustCloseChargeLeast + JoustWheelMargin
			&& wheelSeconds < JoustWheelMostSeconds;
		isWheeling = mayWheel && ((closing > JoustClosingSpeed && (isWheeling || offNoseNow > JoustWheelDegrees)) || isGoingRound
			|| wheelsToAim);
		wheelsToAim = wheelsToAim && isWheeling;
		// (round 17: walking straight with a way round a stone it spent the 2.5 s cap and stopped 56 deg off him)
		wheelSeconds = isWheeling ? wheelSeconds + (turnRate > JoustWheelTurning ? deltaTime : 0.0f) : (isTurningIn ? wheelSeconds : 0.0f);
		context.MoveTowards(context.GetPosition() + wanted * JoustAimMeters, !isClose && !isWheeling);
		return "";
	}

	// How near the player its turning circle on 'side' (+1 left, -1 right, 0 straight on) passes over the next
	// JoustForeseeSeconds
	float ForeseenLeast(EnemyContext& context, const glm::vec3& nose, float speed, float turnRadius, float side) const
	{
		const glm::vec3 target = context.GetTargetPosition();
		glm::vec3 position = context.GetPosition();
		glm::vec3 heading  = nose;
		float least = glm::length(glm::vec2(position.x - target.x, position.z - target.z));
		const float step = 0.1f;
		const float turnPerStep = turnRadius > 0.0f ? speed * step / turnRadius * side : 0.0f;
		for (float t = 0.0f; t < JoustForeseeSeconds; t += step)
		{
			heading  = glm::normalize(glm::rotate(glm::quat(glm::vec3(0.0f, turnPerStep, 0.0f)), heading));
			position += heading * speed * step;
			least = glm::min(least, glm::length(glm::vec2(position.x - target.x, position.z - target.z)));
		}
		return least;
	}

	void StartPhase(bool turnIn)
	{
		isTurningIn  = turnIn;
		phaseSeconds = 0.0f;
		hasTurnSide  = false;
		outLeastSeconds = 0.0f;
	}

	// 'wanted' turned no more than JoustMostTurnDegrees from the nose, on the side kept while it turns (one way round,
	// not the nearer side frame by frame: a player straight behind it swapped sides and it twitched left-right)
	glm::vec3 LimitTurn(EnemyContext& context, const glm::vec3& nose, const glm::vec3& wanted)
	{
		const float off = std::acos(glm::clamp(glm::dot(nose, wanted), -1.0f, 1.0f));
		keepsTurnSideSeconds = glm::max(keepsTurnSideSeconds - context.GetDeltaTime(), 0.0f);
		if (keepsTurnSideSeconds > 0.0f && hasTurnSide)
		{
			// (a side forced away from the player: it turns that way even through a small angle)
			const float turn = glm::min(glm::max(off, glm::radians(JoustFreeSideDegrees)), glm::radians(JoustMostTurnDegrees)) * turnSide;
			return glm::normalize(glm::rotate(glm::quat(glm::vec3(0.0f, turn, 0.0f)), nose));
		}
		if (off < glm::radians(JoustFreeSideDegrees))
		{
			hasTurnSide = false;
			return wanted;
		}
		if (!hasTurnSide)
		{
			// (nearly straight behind, the nearer side is noise: it turns to the freer side)
			if (off > glm::radians(JoustBehindDegrees))
			{
				const glm::vec3 left = glm::rotate(glm::quat(glm::vec3(0.0f, glm::half_pi<float>(), 0.0f)), nose);
				// (both free: the side whose turning circle lies nearer its home - round 9's maker check: the U-turn after
				// a charge north swung west and up the monastery stair)
				const bool isLeftBlocked  = IsWayBlocked(context, left, JoustSideProbeMeters);
				const bool isRightBlocked = IsWayBlocked(context, -left, JoustSideProbeMeters);
				if (isLeftBlocked != isRightBlocked)
					turnSide = isLeftBlocked ? -1.0f : 1.0f;
				else
				{
					const glm::vec3 here = context.GetPosition();
					const float leftToHome  = glm::length(glm::vec2(here.x + left.x * TurnCircleMeters - wayHome.x, here.z + left.z * TurnCircleMeters - wayHome.z));
					const float rightToHome = glm::length(glm::vec2(here.x - left.x * TurnCircleMeters - wayHome.x, here.z - left.z * TurnCircleMeters - wayHome.z));
					turnSide = leftToHome <= rightToHome ? 1.0f : -1.0f;
				}
			}
			else
				turnSide = glm::cross(nose, wanted).y >= 0.0f ? 1.0f : -1.0f;
			hasTurnSide = true;
		}
		const float turn = glm::min(off, glm::radians(JoustMostTurnDegrees)) * turnSide;
		return glm::normalize(glm::rotate(glm::quat(glm::vec3(0.0f, turn, 0.0f)), nose));
	}

	// The curve it will ride for 'length' meters, turning from its nose towards 'wanted' no tighter than its circle,
	// probed a meter at a time
	bool IsCurveBlocked(EnemyContext& context, const glm::vec3& nose, const glm::vec3& wanted, float length, float turnRadius,
		glm::vec3* end = nullptr)
	{
		const float side   = glm::cross(nose, wanted).y >= 0.0f ? 1.0f : -1.0f;
		const float wantedTurn = std::acos(glm::clamp(glm::dot(nose, wanted), -1.0f, 1.0f));
		glm::vec3 position = context.GetPosition();
		glm::vec3 heading  = nose;
		float turned = 0.0f;
		for (float travelled = 0.0f; travelled < glm::min(length, JoustLongestProbe); travelled += JoustProbeStep)
		{
			// (turnRadius 0: it turns on the spot first, then goes straight)
			const float step = turnRadius > 0.0f ? glm::min(JoustProbeStep / turnRadius, wantedTurn - turned) : wantedTurn - turned;
			if (step > 0.0f)
			{
				heading = glm::normalize(glm::rotate(glm::quat(glm::vec3(0.0f, step * side, 0.0f)), heading));
				turned += step;
			}
			if (IsSegmentBlocked(context, position, heading, JoustProbeStep))
				return true;
			position += heading * JoustProbeStep;
			// (its own ground ends at a fence JoustFenceMeters from home, while the player is on it: past it, going on
			// out counts as blocked - round 11: ridden north past the king, every free way along the monastery's front
			// led on into its portal)
			const float fromHome = HorizontalDistanceTo(position, wayHome);
			if (fromHome > wayFenceLimit && fromHome > HorizontalDistanceTo(position - heading * JoustProbeStep, wayHome))
				return true;
		}
		if (end)
			*end = position;
		return false;
	}

	// The way nearest to 'wanted' (of a few turned from it) whose curve is free; 'wanted' itself is skipped when it was
	// just found blocked (tested by a shorter straight ray, a stone the curve saw came back "free" - round 5)
	// Of the free ways, the first whose curve ends on its own ground (within the leash of home) and not far beyond the
	// out distance from the player is taken; none such: the first free one (round 9: a free way through the monastery's
	// portal, and free ways off a stone cluster leading away from the king for good)
	glm::vec3 ChooseFreeWay(EnemyContext& context, const glm::vec3& nose, const glm::vec3& wanted, float length,
		float turnRadius, bool isWantedBlocked)
	{
		const float preferred = glm::cross(nose, wanted).y >= 0.0f ? 1.0f : -1.0f;
		bool hasFree = false;
		glm::vec3 firstFree(0.0f);
		float bestScore = 0.0f;
		// (never exactly behind: a turn to a point straight behind it has no side, and it stood wedged for good)
		for (float degrees : { 0.0f, 25.0f, 50.0f, 75.0f, 100.0f, 125.0f, 150.0f, 170.0f })
		{
			if (degrees == 0.0f && isWantedBlocked)
				continue;
			for (float sign : { preferred, -preferred })
			{
				const glm::vec3 way = glm::rotate(glm::quat(glm::vec3(0.0f, glm::radians(degrees) * sign, 0.0f)), wanted);
				glm::vec3 end;
				if (!IsCurveBlocked(context, nose, way, length, turnRadius, &end))
				{
					if (IsOnOwnGround(context, end))
						return way;
					// (none on its own ground: the free way that strays least - beyond the leash, beyond the reach of the
					// player, or turning in, far from him. Round 10: the first free one pointed 130 degrees away from the
					// king and the loop broke his lock; round 11: the first free one ran on through the monastery portal)
					const float fromHome   = HorizontalDistanceTo(end, wayHome);
					const float fromTarget = HorizontalDistanceTo(end, context.GetTargetPosition());
					const float score = glm::max(fromHome - wayHomeLimit, 0.0f)
						+ (wayPrefersTarget ? fromTarget : glm::max(fromTarget - wayTargetLimit, 0.0f));
					if (!hasFree || score < bestScore)
					{
						firstFree = way;
						bestScore = score;
					}
					hasFree = true;
				}
				if (degrees == 0.0f)
					break;
			}
		}
		if (hasFree)
			return firstFree;
		return glm::rotate(glm::quat(glm::vec3(0.0f, glm::radians(170.0f) * preferred, 0.0f)), nose);
	}

	static float HorizontalDistanceTo(const glm::vec3& a, const glm::vec3& b)
	{
		return glm::length(glm::vec2(a.x - b.x, a.z - b.z));
	}

	bool IsOnOwnGround(EnemyContext& context, const glm::vec3& point) const
	{
		// (out beyond a limit already, a way that comes back towards it counts: none ended within it, and the first free
		// way took it on round the monastery's front - the maker check)
		const glm::vec3 here = context.GetPosition();
		const glm::vec3 target = context.GetTargetPosition();
		const float homeThen = glm::length(glm::vec2(point.x - wayHome.x, point.z - wayHome.z));
		const float homeNow  = glm::length(glm::vec2(here.x - wayHome.x, here.z - wayHome.z));
		const float targetThen = glm::length(glm::vec2(point.x - target.x, point.z - target.z));
		const float targetNow  = glm::length(glm::vec2(here.x - target.x, here.z - target.z));
		// (turning in, only a way that brings it nearer the player: within the limit, one 130 degrees off him was taken)
		// (round 11: beyond its out distance too, in any phase - riding out it took ways straight away from him)
		const bool isNearTarget = wayPrefersTarget ? targetThen < targetNow : (targetThen <= wayTargetLimit || targetThen < targetNow);
		return (homeThen <= wayHomeLimit || homeThen < homeNow) && isNearTarget;
	}

	// The side of the player whose charge line (the real one, beside him, and its carry past him) is free: +1, -1, or 0
	static float FindFreeChargeSide(EnemyContext& context, const MeleeEnemyComponent& settings, float distance,
		float carry = JoustCarryMeters)
	{
		glm::vec3 toTarget = context.GetTargetPosition() - context.GetPosition();
		toTarget.y = 0.0f;
		if (glm::length(toTarget) < 1e-3f)
			return 0.0f;
		const glm::vec3 heading = glm::normalize(toTarget);
		const glm::vec3 right = glm::cross(heading, glm::vec3(0.0f, 1.0f, 0.0f));
		// (a player walking across its way: first the side he walks towards - its line then lies past where he is going,
		// and he never has to cross it; on the other side he walked into it and the horse stood against him - round 10)
		float first = RandomSide();
		if (const PhysicsBodyComponent* targetBody = context.GetEntityManager().GetComponent<PhysicsBodyComponent>(context.GetTargetID()))
		{
			const float across = glm::dot(glm::vec3(targetBody->velocity.x, 0.0f, targetBody->velocity.z), right);
			if (std::abs(across) > ChargeWalkAcrossSpeed)
				first = across > 0.0f ? 1.0f : -1.0f;
		}
		for (float side : { first, -first })
		{
			glm::vec3 line = context.GetTargetPosition() + right * side * settings.chargePassSide - context.GetPosition();
			line.y = 0.0f;
			if (!IsWayBlocked(context, line, glm::min(glm::length(line) + carry, JoustLongestProbe)))
			{
				chosenChargeSide = side;
				return side;
			}
		}
		return 0.0f;
	}

public:
	// The side the last charge was found free on (ChargeState takes it)
	static inline float chosenChargeSide = 0.0f;

private:
	float     stoodSeconds       = 0.0f;
	float     wheelSide          = 1.0f;
	bool      isTurningIn        = false;
	float     phaseSeconds       = 0.0f;
	float     sinceChargeSeconds = 0.0f;
	float     avoidSecondsLeft   = 0.0f;
	glm::vec3 avoidDirection     = glm::vec3(0.0f);
	float     stuckSeconds       = 0.0f;
	bool      hasTurnSide        = false;
	float     turnSide           = 1.0f;
	float     keepsTurnSideSeconds = 0.0f;
	float     farSeconds         = 0.0f;
	glm::vec3 wayHome            = glm::vec3(0.0f);
	float     wayHomeLimit       = 1e9f;
	float     wayFenceLimit      = 1e9f;
	bool      wayPrefersTarget   = false;
	bool      isWheeling         = false;
	bool      hasCharged         = false;
	float     wheelSeconds       = 0.0f;
	bool      wheelsToAim        = false;
	float     outLeastSeconds    = 0.0f;
	float     smoothSpeed        = 0.0f;
	float     lastNoseYaw        = 0.0f;
	bool      hasNoseYaw         = false;
	float     wayTargetLimit     = 1e9f;
};

// The pause after an attack: the same every time, or drawn between the two (see attackCooldownMaxSeconds)
float ChooseAttackCooldown(const MeleeEnemyComponent& settings)
{
	if (settings.attackCooldownMaxSeconds <= settings.attackCooldownSeconds)
		return settings.attackCooldownSeconds;
	return glm::mix(settings.attackCooldownSeconds, settings.attackCooldownMaxSeconds, EnemyContext::GetRandomFraction());
}

// One heavy attack, or a few light ones in a row (each next one is asked for while the previous plays, like a player's combo)
class AttackState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		const MeleeEnemyComponent& settings = GetSettings(context);
		// (a blow that wants room - AttackMove::minDistance - either steps back for it first (makeRoomChance) or gives
		// way: a heavy one to the light ones, a combo ends early. The review of round 5: at sword range it only ever
		// punched - it steps back for its whole combo too)
		const bool wantsHeavy = EnemyContext::GetRandomFraction() < settings.heavyAttackChance;
		const bool hasRoom    = context.IsHeavyAttackInRange();
		const int  lightCombo = RandomLightCombo(settings.maxLightCombo);
		const bool needsRoom  = wantsHeavy ? !hasRoom : (lightCombo >= 2 && !context.IsLightAttackInRange(1));
		makesRoom   = needsRoom && context.HasBackstep()
			&& EnemyContext::GetRandomFraction() < (wantsHeavy ? settings.makeRoomChance : settings.comboMakeRoomChance);
		roomForHeavy = wantsHeavy;
		const bool isHeavy = wantsHeavy && hasRoom;

		lightAttacksLeft      = wantsHeavy && (isHeavy || makesRoom) ? 0 : lightCombo - 1;
		endsWithFinisher      = !isHeavy && !makesRoom && EnemyContext::GetRandomFraction() < settings.finisherChance;
		lastAttackNumber      = context.GetAttackNumber();
		hasStartedFirstAttack = false;
		waitsUntil            = AttackStartGraceSeconds;

		context.Stop();
		if (makesRoom)
			context.Dodge(glm::vec3(0.0f)); // with no direction held: a backstep, played to its end
		else
			context.RequestAction(isHeavy ? CharacterAction::HeavyAttack : CharacterAction::LightAttack);
	}

	std::string Update(EnemyContext& context) override
	{
		CountStartedAttacks(context);

		if (context.IsBusy())
		{
			// (the heavy blow is asked for while the step back plays, so it follows it at once: asked for after it, a
			// frame of walking flickered between the two)
			// (only once there is the room: a target that followed it in gets a light blow after it instead)
			// (asked for again every frame, the latest wins: the heavy one once there is room for it - give or take
			// makeRoomSlack -, a light one while the target keeps following it in)
			if (makesRoom && context.GetSecondsInState() >= AttackStartGraceSeconds)
				context.RequestAction(roomForHeavy && HasMadeRoom(context) ? CharacterAction::HeavyAttack : CharacterAction::LightAttack);
			else if (!makesRoom)
				AskForNextLightAttack(context);
			return "";
		}

		if (context.GetSecondsInState() < waitsUntil)
			return "";

		// The step back is over (or was cut short by a hit) and no blow followed it: the heavy one when there is room
		// now, a light one when the target followed it in
		if (makesRoom)
		{
			makesRoom  = false;
			waitsUntil = context.GetSecondsInState() + AttackStartGraceSeconds;
			context.RequestAction(roomForHeavy && context.IsHeavyAttackInRange(GetSettings(context).makeRoomSlack)
				? CharacterAction::HeavyAttack : CharacterAction::LightAttack);
			return "";
		}

		context.StartAttackCooldown(ChooseAttackCooldown(GetSettings(context)));
		return Recover;
	}

private:
	int          lightAttacksLeft      = 0;
	bool         endsWithFinisher      = false;
	unsigned int lastAttackNumber      = 0;
	bool         hasStartedFirstAttack = false;
	bool         makesRoom             = false;
	bool         roomForHeavy          = false;
	float        waitsUntil            = 0.0f;

	// Far enough now for what the step back was for: the heavy blow, or the second blow of the combo
	bool HasMadeRoom(EnemyContext& context) const
	{
		return roomForHeavy ? context.IsHeavyAttackInRange(GetSettings(context).makeRoomSlack) : context.IsLightAttackInRange(1);
	}

	// The first attack that starts is the one asked for in Enter, every next one is a link of the combo
	void CountStartedAttacks(EnemyContext& context)
	{
		const unsigned int attackNumber = context.GetAttackNumber();
		if (attackNumber == lastAttackNumber)
			return;

		// The finisher is the last link: once a heavy attack started after the light ones nothing more is asked for
		if (hasStartedFirstAttack && lightAttacksLeft == 0)
			endsWithFinisher = false;
		// (the blow a step back made room for has started)
		makesRoom = false;
		if (hasStartedFirstAttack)
			lightAttacksLeft = std::max(lightAttacksLeft - 1, 0);

		hasStartedFirstAttack = true;
		lastAttackNumber      = attackNumber;
	}

	void AskForNextLightAttack(EnemyContext& context)
	{
		const bool isTargetClose = context.GetDistanceToTarget() <= GetSettings(context).attackDistance * ComboReachFactor;
		if (!isTargetClose)
			return;

		// (a next blow that wants more room than there is ends the combo - AttackMove::minDistance)
		if (lightAttacksLeft > 0 && !context.IsNextLightAttackInRange())
			lightAttacksLeft = 0;

		if (lightAttacksLeft > 0)
			context.RequestAction(CharacterAction::LightAttack);
		else if (endsWithFinisher && hasStartedFirstAttack && context.IsHeavyAttackInRange())
			context.RequestAction(CharacterAction::HeavyAttack);
	}
};

// A rider's charge: it gallops to a point past the player, 'chargePassSide' meters to the side it comes from, and its
// rider swings as the player comes level with the saddle (see MeleeEnemyComponent::chargePassSide)
class ChargeState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.LookAtTarget(false);
		hasStruck = false;
		heldUpSeconds = 0.0f;
		hasTriedOtherSide = false;
		jamFrom = context.GetPosition();
		jamSeconds = 0.0f;
		glm::vec3 toTarget = context.GetTargetPosition() - context.GetPosition();
		toTarget.y = 0.0f;
		heading = glm::length(toTarget) > 1e-3f ? glm::normalize(toTarget) : glm::vec3(0.0f, 0.0f, 1.0f);
		// (either side, drawn each time: past the side it came from it always cut from the same flank; a jousting beast
		// takes the side its Chase found free)
		side = ChaseState::chosenChargeSide != 0.0f ? ChaseState::chosenChargeSide : RandomSide();
		ChaseState::chosenChargeSide = 0.0f;
		AimHeadingAtPassingPoint(context);
		AimPast(context);
	}

	std::string Update(EnemyContext& context) override
	{
		if (HasLostTarget(context))
			return ReturnHome;

		const MeleeEnemyComponent& settings = GetSettings(context);
		if (context.GetDistanceToTarget() > ChargeSteerUntil && !hasStruck)
		{
			AimHeadingAtPassingPoint(context);
		}
		else if (!hasStruck)
			KeepLineBesidePlayer(context);
		AimPast(context);
		context.MoveTowards(aim, true);

		if (!hasStruck && IsPlayerComingLevel(context, settings))
		{
			MountSystem::StrikeFromSaddle(context.GetEntityManager(), context.GetEntityID());
			hasStruck = true;
		}

		// (held up - a stone, a fire in its way - it gives the charge up: it pushed into the plains bonfire for 7 s)
		const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
		const float speed = body ? glm::length(glm::vec2(body->velocity.x, body->velocity.z)) : 0.0f;
		const bool isHeldUp = body && speed < ChargeHeldUpSpeed;
		// (a stone within its braking distance on its line: it gives the charge up before it hits it - it charged into
		// the rune stone beside the king, 9.6 m/s to nothing)
		if (const CharacterControllerComponent* steering = context.TryGet<CharacterControllerComponent>();
		    steering && steering->turnRadius > 0.0f && speed > ChargeHeldUpSpeed && IsWayBlocked(context, heading, GetBrakeMeters(speed)))
		{
			// (given up at once, before its blow, it re-aims after a moment: 13 of 46 charges at a fighting king were
			// dropped within 1.4 s and the full pause after them cost the next one - round 13)
			const bool isEarly = !hasStruck && context.GetSecondsInState() < ChargeEarlyGiveUpSeconds;
			// (round 17: 11 of 74 charges at a fighting king dropped within 0.3-0.6 s by a stone on the line, then it
			// pivoted beside him: early, it first tries passing him on his other side)
			// (round 18: tried 7 m from him it swerved across his front and missed at 0.96 m - only from
			// ChargeOtherSideFrom)
			if (isEarly && !hasTriedOtherSide && context.GetDistanceToTarget() >= ChargeOtherSideFrom)
			{
				hasTriedOtherSide = true;
				const float keptSide = side;
				const glm::vec3 keptHeading = heading;
				side = -side;
				AimHeadingAtPassingPoint(context);
				if (!IsWayBlocked(context, heading, GetBrakeMeters(speed)))
				{
					if (CombatLog::IsOn())
						CombatLog::Event("charge other side d " + std::to_string(context.GetDistanceToTarget()).substr(0, 5));
					AimPast(context);
					return "";
				}
				side    = keptSide;
				heading = keptHeading;
			}
			if (CombatLog::IsOn())
				CombatLog::Event(std::string("charge drop") + (isEarly ? " early" : "") + " d "
					+ std::to_string(context.GetDistanceToTarget()).substr(0, 5));
			context.StartAttackCooldown(isEarly ? ChargeEarlyGiveUpPause : ChooseAttackCooldown(settings));
			return Chase;
		}
		heldUpSeconds = isHeldUp && context.GetSecondsInState() > ChargeHeldUpGrace ? heldUpSeconds + context.GetDeltaTime() : 0.0f;
		// (the horseman's review, round 19: squeezed between the king and two wolves after a missed cut it shook 0.3 m
		// every frame for 1.3 s, galloping on the spot - its speed read ~9 m/s, so it was never held up: a charge that
		// goes nowhere over ChargeJamSeconds is ended)
		jamSeconds += context.GetDeltaTime();
		if (jamSeconds >= ChargeJamSeconds)
		{
			glm::vec3 moved = context.GetPosition() - jamFrom;
			moved.y = 0.0f;
			const bool isJammed = glm::length(moved) < ChargeJamMeters && context.GetSecondsInState() > ChargeHeldUpGrace;
			jamFrom    = context.GetPosition();
			jamSeconds = 0.0f;
			if (isJammed)
			{
				if (CombatLog::IsOn())
					CombatLog::Event("charge jammed d " + std::to_string(context.GetDistanceToTarget()).substr(0, 5));
				context.StartAttackCooldown(ChooseAttackCooldown(settings));
				return Chase;
			}
		}
		if (AlongLine(context) < settings.chargeOverrun - ChargeArrivedDistance && context.GetSecondsInState() < ChargeMostSeconds
		    && heldUpSeconds < ChargeHeldUpSeconds)
			return "";
		context.StartAttackCooldown(ChooseAttackCooldown(settings));
		return Chase;
	}

private:
	glm::vec3 heading = glm::vec3(0.0f, 0.0f, 1.0f);
	glm::vec3 aim     = glm::vec3(0.0f);
	float     side    = 1.0f;
	bool      hasStruck = false;
	bool      hasTriedOtherSide = false;
	glm::vec3 jamFrom = glm::vec3(0.0f);
	float     jamSeconds = 0.0f;
	float     heldUpSeconds = 0.0f;
	glm::vec3 targetLead = glm::vec3(0.0f);

	glm::vec3 Right() const { return glm::cross(heading, glm::vec3(0.0f, 1.0f, 0.0f)); }

	// The line runs from where it is through the point beside the player (aimed at the player himself, it started 1.3 m
	// off its own line and passed him at ~1.0 m - the review of the horseman). A player walking is led: the point is
	// beside where he will be when it comes level (aimed at where he was, it stopped dead against his chest - round 8)
	void AimHeadingAtPassingPoint(EnemyContext& context)
	{
		glm::vec3 lead(0.0f);
		if (const PhysicsBodyComponent* targetBody = context.GetEntityManager().GetComponent<PhysicsBodyComponent>(context.GetTargetID()))
		{
			const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
			const float speed = body ? glm::max(glm::length(glm::vec2(body->velocity.x, body->velocity.z)), 1.0f) : 1.0f;
			const float secondsToLevel = glm::min(context.GetDistanceToTarget() / speed, ChargeLeadMostSeconds);
			lead = glm::vec3(targetBody->velocity.x, 0.0f, targetBody->velocity.z) * secondsToLevel;
		}
		for (int i = 0; i < 3; ++i)
		{
			targetLead = lead;
			ClampLeadToSide(context);
			glm::vec3 toPoint = PassingPoint(context) - context.GetPosition();
			toPoint.y = 0.0f;
			if (glm::length(toPoint) > 1e-3f)
				heading = glm::normalize(toPoint);
		}
	}

	// Close in, the heading is kept but the line still moves sideways with where the player is going (round 9: a king
	// stepping into the line 0.5 s before contact had the horse stand against him at 1.9 m)
	void KeepLineBesidePlayer(EnemyContext& context)
	{
		const PhysicsBodyComponent* targetBody = context.GetEntityManager().GetComponent<PhysicsBodyComponent>(context.GetTargetID());
		const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
		if (!targetBody || !body)
			return;
		const float speed = glm::max(glm::length(glm::vec2(body->velocity.x, body->velocity.z)), 1.0f);
		const float seconds = glm::min(context.GetDistanceToTarget() / speed, ChargeLeadMostSeconds);
		const glm::vec3 walk = glm::vec3(targetBody->velocity.x, 0.0f, targetBody->velocity.z) * seconds;
		targetLead = Right() * glm::dot(walk, Right());
		ClampLeadToSide(context);
	}

	// The lead never brings the line nearer than ChargeLineLeastShare of the pass distance to where the player is now
	// (round 10: led towards the side it passes on, the line lay through him and he walked straight into the horse)
	void ClampLeadToSide(const EnemyContext& context)
	{
		const float pass = GetSettings(context).chargePassSide;
		const float lateral = glm::dot(targetLead, Right()) * side;
		const float least = -(1.0f - ChargeLineLeastShare) * pass;
		if (lateral < least)
			targetLead += Right() * side * (least - lateral);
	}

	// The line it rides: through the point 'chargePassSide' beside the player, along its heading
	glm::vec3 PassingPoint(const EnemyContext& context) const
	{
		return context.GetTargetPosition() + targetLead + Right() * side * GetSettings(context).chargePassSide;
	}

	// How far along that line it is (0: level with the player)
	float AlongLine(const EnemyContext& context) const
	{
		return glm::dot(context.GetPosition() - PassingPoint(context), heading);
	}

	// A point ChargeLookAhead meters further along the line than it is: it closes onto the line at once and keeps on it
	// (aimed straight at the end, it passed the player at under half the side distance and braked into him)
	void AimPast(const EnemyContext& context)
	{
		const float along = glm::min(AlongLine(context) + ChargeLookAhead, GetSettings(context).chargeOverrun);
		aim = PassingPoint(context) + heading * along;
		aim.y = context.GetPosition().y;
	}

	// Where the mount will be when a swing started now lands: the player then within reach beside the saddle
	bool IsPlayerComingLevel(const EnemyContext& context, const MeleeEnemyComponent& settings) const
	{
		const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
		glm::vec3 velocity = body ? body->velocity : glm::vec3(0.0f);
		velocity.y = 0.0f;
		const glm::vec3 direction = glm::length(velocity) > 0.5f ? glm::normalize(velocity) : heading;
		glm::vec3 fromSaddle = context.GetTargetPosition() - (context.GetPosition() + velocity * settings.chargeStrikeLeadSeconds);
		fromSaddle.y = 0.0f;
		const float along  = glm::dot(fromSaddle, direction);
		const float across = glm::length(fromSaddle - direction * along);
		return std::abs(along) <= ChargeStrikeAlong && across <= settings.chargeStrikeReach;
	}
};

// One jump at the player, then the usual pause after an attack
class LeapState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.Stop();
		context.RequestAction(CharacterAction::LeapAttack);
	}

	std::string Update(EnemyContext& context) override
	{
		if (context.IsBusy() || context.GetSecondsInState() < AttackStartGraceSeconds)
			return "";

		context.StartAttackCooldown(ChooseAttackCooldown(GetSettings(context)));
		return Recover;
	}
};

// One spell at the player (see SpellCasterComponent), then the usual pause after an attack
class CastState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.Stop();
		hasCast = SpellSystem::TryCastSpell(context.GetEntityManager(), context.GetEntityID(), context.GetDistanceToTarget());
	}

	std::string Update(EnemyContext& context) override
	{
		if (hasCast && (context.IsBusy() || context.GetSecondsInState() < AttackStartGraceSeconds))
			return "";

		context.StartAttackCooldown(ChooseAttackCooldown(GetSettings(context)));
		return hasCast ? Recover : Chase;
	}

private:
	bool hasCast = false;
};

class RecoverState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		side = RandomSide();
	}

	std::string Update(EnemyContext& context) override
	{
		if (HasLostTarget(context))
			return ReturnHome;

		if (WantsToDodge(context, EvadeState::isNextFromSpell))
			return Evade;
		if (WantsToGuard(context))
			return Guard;

		// No time to circle: it stands its ground (a step aside for one frame flicked the legs into a strafe and back)
		if (GetSettings(context).recoverSeconds <= 0.0f)
		{
			context.Stop();
			return Chase;
		}

		context.CircleTarget(side);

		return context.GetSecondsInState() >= GetSettings(context).recoverSeconds ? Chase : "";
	}

private:
	float side = 1.0f;
};

class ReturnHomeState : public EnemyState
{
public:
	void Enter(EnemyContext& context) override
	{
		context.LookAtTarget(false);
		heldUpSeconds = 0.0f;
	}

	std::string Update(EnemyContext& context) override
	{
		const bool isTargetCloseAgain = context.GetDistanceToTarget() < GetSettings(context).giveUpDistance * SeeAgainFactor;

		if (context.CanSeeTarget() && isTargetCloseAgain)
			return Chase;

		// A jousting beast (one that turns in a circle) that wheeled out too far rides back into the fight even unseen -
		// and, held up on its way home, it stops pushing and stands (the horseman's review, round 11: it pushed a stone on
		// its way home for 30 s while the king, 27 m off behind the stones, walked about)
		const CharacterControllerComponent* steering = context.TryGet<CharacterControllerComponent>();
		if (steering && steering->turnRadius > 0.0f)
		{
			if (isTargetCloseAgain)
				return Chase;
			const PhysicsBodyComponent* body = context.TryGet<PhysicsBodyComponent>();
			const float speed = body ? glm::length(glm::vec2(body->velocity.x, body->velocity.z)) : 0.0f;
			heldUpSeconds = speed < ReturnHeldUpSpeed ? heldUpSeconds + context.GetDeltaTime() : 0.0f;
			if (heldUpSeconds > ReturnHeldUpSeconds)
			{
				heldUpSeconds = 0.0f;
				return EnemyStateNames::Idle;
			}
		}

		const bool isAlly = context.GetEnemy().isAlly;
		if (context.GetDistanceToHome() <= (isAlly ? AllyArrivedDistance : ArrivedHomeDistance))
			return EnemyStateNames::Idle;

		context.MoveTowards(context.GetEnemy().homePosition, isAlly && context.GetDistanceToHome() > AllyRunDistance);
		return "";
	}

private:
	float heldUpSeconds = 0.0f;
};

}

void MeleeEnemy::AddStates(EnemyStateMachine& stateMachine)
{
	stateMachine.SetState(EnemyStateNames::Idle, std::make_unique<WatchState>());
	stateMachine.SetState(Chase,                 std::make_unique<ChaseState>());
	stateMachine.SetState(Attack,                std::make_unique<AttackState>());
	stateMachine.SetState(Leap,                  std::make_unique<LeapState>());
	stateMachine.SetState(Cast,                  std::make_unique<CastState>());
	stateMachine.SetState(Evade,                 std::make_unique<EvadeState>());
	stateMachine.SetState(Guard,                 std::make_unique<GuardState>());
	stateMachine.SetState(Recover,               std::make_unique<RecoverState>());
	stateMachine.SetState(ReturnHome,            std::make_unique<ReturnHomeState>());
	stateMachine.SetState(Charge,                std::make_unique<ChargeState>());
}

void MeleeEnemy::AddWithRequiredComponents(EntityManager& entityManager, unsigned int entityID)
{
	if (!entityManager.GetComponent<EnemyComponent>(entityID))
		EnemySystem::AddWithRequiredComponents(entityManager, entityID);

	entityManager.AddComponent<MeleeEnemyComponent>(entityID);
}

}
