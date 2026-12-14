#pragma once

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// A kind of enemy: a sword fighter that chases the player, attacks up close, circles and gives up when the player gets away
// With 'leapAttackDistance' set (and a Leap Attack animation in its Character Actions) it also jumps at a player who keeps
// a distance: anywhere between 'attackDistance' and 'leapAttackDistance' (a boss closing the gap)
//
// How to use it: Add Component > Melee Enemy (it adds the Enemy it is built on). Its states are
// Idle, Chase, Attack, Recover, ReturnHome (see MeleeEnemy.h), the numbers below tune them in the Inspector
struct MeleeEnemyComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxDistance = 100.0f;
	static constexpr float MaxSeconds  = 10.0f;

	// Close enough to swing, far enough to run, so far that it gives up and walks back home
	float attackDistance = 2.0f;
	float runDistance    = 6.0f;
	float giveUpDistance = 18.0f;

	// Up to this far it jumps at the player (Leap Attack) instead of walking up. 0: it never leaps
	float leapAttackDistance = 0.0f;

	// Closer than this it steps back (still facing the target) before it swings: a big blade swung from too close passes
	// through the target's head (the review of the Chain Warden: his overhead chop started at 1.35 m). 0: off
	float minAttackDistance = 0.0f;

	// Time between two attacks, the chance (0..1) that an attack is a heavy one, how many light attacks it chains at most
	float attackCooldownSeconds = 1.4f;
	float heavyAttackChance     = 0.25f;
	int   maxLightCombo         = 2;

	// Above 'attackCooldownSeconds': every pause after an attack is drawn between the two, so its rhythm can't be
	// counted (a giant stood exactly 1.84 s after every blow - the review of the enemies' round 4). 0: always the same
	float attackCooldownMaxSeconds = 0.0f;

	// Making room: a heavy blow chosen with the target closer than the blow wants (AttackMove::minDistance) is, with
	// this chance (0..1), taken after a step back (its Backstep animation) instead of being swapped for light ones.
	// 0: closer in it only ever swings its light blows
	float makeRoomChance = 0.0f;
	// The same for a light combo whose second blow wants more room than there is: with this chance the step back comes
	// first and the whole combo after it (0: the combo just ends after its first blow)
	float comboMakeRoomChance = 0.0f;
	// After a step back made for a heavy blow, the blow is still taken this many meters closer than it wants (a target
	// who follows the step in mostly met a light blow after it - the review of the enemies' round 6); the blow's own
	// step then backs off what is missing (AttackMove::minDistance)
	float makeRoomSlack = 0.0f;

	// The chance (0..1) that a combo of light attacks ends with a heavy one (a finisher the player has to read)
	float finisherChance = 0.0f;

	// How long it circles the player after attacking before it comes in again (0: it doesn't circle, it stands its ground)
	float recoverSeconds = 1.0f;

	// Getting out of the way: with this chance (0..1) it dodges a blow the player starts within 'dodgeDistance'
	// and a spell about to reach it (a backstep, or a roll to the side when it has that animation), then comes
	// right back in. No more often than every 'dodgeCooldownSeconds'. 0: it never dodges
	float dodgeChance          = 0.0f;
	float dodgeDistance        = 3.5f;
	float dodgeCooldownSeconds = 2.5f;

	// Holding its guard (Sekiro): with this chance (0..1) it raises its block against a blow the player starts within
	// 'dodgeDistance' (when it doesn't dodge it), holds it for 'guardSeconds', then strikes back. It needs a Block
	// animation and a Shield child (it may be unseen: a guard on the weapon hand). Blocked blows fill its posture
	float guardChance  = 0.0f;
	float guardSeconds = 0.9f;

	// A rider's mount (a Mount with a riderEntity): it doesn't stop to fight - from 'chargeFromDistance' meters or
	// more it gallops past the player 'chargePassSide' meters to one side, its rider cuts as the player comes level
	// with the saddle (within 'chargeStrikeReach' to the side), it rides on 'chargeOverrun' meters past, turns and
	// comes again after its attack cooldown. 0: off (it fights as a swordsman)
	float chargePassSide     = 0.0f;
	float chargeFromDistance = 9.0f;
	float chargeOverrun      = 9.0f;
	float chargeStrikeReach  = 3.0f;
	// The rider's swing starts this long before the player is level with the saddle (its blow lands then)
	float chargeStrikeLeadSeconds = 0.5f;

	// ========== Filled while the game plays, not saved with the scene ==========

	// The player's attack and the projectile it already made up its mind about (one throw of the dice for each)
	unsigned int judgedTargetAttackNumber = 0;
	unsigned int judgedProjectileNumber   = 0;
	unsigned int judgedGuardAttackNumber  = 0;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<MeleeEnemyComponent>("Melee Enemy", EngineAssets::Icons::StateMachine,
			{
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, attackDistance,        PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, runDistance,           PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, giveUpDistance,        PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, leapAttackDistance,    PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, minAttackDistance,     PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, attackCooldownSeconds, PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, attackCooldownMaxSeconds, PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, makeRoomChance,        PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, comboMakeRoomChance,   PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, makeRoomSlack,         PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, heavyAttackChance,     PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(MeleeEnemyComponent, maxLightCombo, PropertyDataType::Int),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, finisherChance,        PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, recoverSeconds,        PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, dodgeChance,           PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, dodgeDistance,         PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, dodgeCooldownSeconds,  PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, guardChance,           PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, guardSeconds,          PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, chargePassSide,        PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, chargeFromDistance,    PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, chargeOverrun,         PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, chargeStrikeReach,     PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MeleeEnemyComponent, chargeStrikeLeadSeconds, PropertyDataType::Float, 0.0f, 2.0f)
			});
	}
};

}
