#include "Core/SuntaPreCompiled.h"
#include "CutsceneSystem.h"
#include "DeveloperCheats.h"
#include "HUDSystem.h"

#include <cctype>
#include <cmath>
#include <vector>

#include "CharacterActionsSystem.h"
#include "CharacterControllerSystem.h"
#include "FollowCameraSystem.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "Audio/Audio.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/KeyCodes.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Renderer/UIRenderer.h"
#include "Renderer/Texture.h"
#include "Renderer/VideoPlayer.h"
#include "Core/VirtualFileSystem.h"
#include "Scene/EntityHierarchy.h"
#include "Core/ResourceManager.h"
#include "Physics/CollisionShapes.h"
#include "Renderer/Model.h"
#include "Effects/ParticleSystem.h"

namespace Sunta
{

namespace
{

constexpr int         SkipKey          = SUNTA_KEY_E;
// A scene is skipped by holding E this long, a ring filling beside the hint (a tap skipped it: the E that crossed a fog
// gate, mashed in the walk through it, skipped the boss's intro - the reviews of 2026-12-11/12). A key already down
// when the scene starts counts only once it was let go; the shots of a chain share the hold
// (how long: CutsceneComponent::skipHoldSeconds; 0 = a press skips, as it did at first)
constexpr float       MaxStepSeconds   = 0.1f;   // a long frame doesn't jump the scene (or the hold) on
constexpr const char* SkipHint         = "Hold [E] to skip";
constexpr const char* SkipPressHint    = "[E] skip";
constexpr float       SkipRingRadius   = 7.0f;
constexpr float       SkipHintMargin   = 18.0f;  // from the right edge of the screen

// The hold of the skip key (see SkipHoldSeconds). Skipped, the scene ends on the next frame (see IsSkipping)
struct SkipHold
{
	float heldSeconds = 0.0f;
	float holdSeconds = 0.0f;    // how long this scene wants it held (0: a press)
	bool  isArmed     = false;   // the key was seen up since the scene started
	bool  isSkipping  = false;
};

SkipHold& GetSkipHold()
{
	static SkipHold hold;
	return hold;
}

// The black bars: part of the screen's height each, and how long they take to slide in and out
constexpr float BarHeight      = 0.12f;
constexpr float BarFadeSeconds = 0.6f;

// The cutscene's sound fades out this long when it ends or is skipped
constexpr float SoundFadeOutSeconds = 0.4f;
// After a cutscene the bars wait this long before sliding out: the next shot of a sequence keeps them
constexpr float BarLingerSeconds = 0.9f;
// A cutscene started this soon after the game started opens the game: it starts in the black (there is no game yet to
// fade out of, a frame of it before the black would flash)
constexpr float OpeningSeconds = 0.2f;
// When a cutscene ends, the game's camera flies on from where the cutscene's camera was (no jump to wherever it was
// before) over this long
constexpr float HandOffSeconds = 0.5f;
// A scene that ends in the black this far from the player (a raven's flight over a distant arena) hands nothing on: the
// game's camera comes back out of the black behind the player, instead of swooping 30 m back through walls
constexpr float FarHandOffDistance = 12.0f;
// A crowd (see crowdAnimationEntity) without Character Actions changes into its animation over this long
constexpr float CrowdBlendSeconds = 0.4f;

// Seconds since the game started (see OpeningSeconds)
float& GetSecondsSinceStart()
{
	static float seconds = 0.0f;
	return seconds;
}

// How far the bars are in (0..1), shared by every cutscene so a sequence of shots shows them once
struct Letterbox
{
	float shown          = 0.0f;
	float secondsWithout = 0.0f;
	bool  isHeld         = false;
};

Letterbox& GetLetterbox()
{
	static Letterbox letterbox;
	return letterbox;
}

constexpr float     TitleHeight = 84.0f;
// The title comes out of nothing over this long
constexpr float     TitleFadeInSeconds = 1.5f;
const glm::vec4     TitleColor  = glm::vec4(0.92f, 0.78f, 0.52f, 1.0f);
constexpr float     HintHeight  = 18.0f;
constexpr float     PromptHeight = 30.0f;
// A many-press moment (waitPresses): the button on the screen, how fast its pop fades, how hard each press shakes
constexpr float     PressButtonRadiusOfHeight = 0.065f;
constexpr float     PressPopFadePerSecond     = 7.0f;
constexpr float     PressShake                = 0.15f;

// A beat (see CutsceneComponent::beatAtSeconds): how far the view trembles at full strength (degrees), how fast, for how
// long it dies away; the flash's color and length
constexpr float     BeatShakeDegrees = 2.2f;
constexpr float     BeatShakeSpeed   = 38.0f;
constexpr float     BeatShakeSeconds = 0.6f;
const glm::vec3     BeatFlashColor   = glm::vec3(1.0f, 0.93f, 0.85f);
constexpr float     BeatFlashSeconds = 0.35f;
const glm::vec4     HintColor   = glm::vec4(0.7f, 0.7f, 0.7f, 0.6f);
const glm::vec3     WorldUp     = glm::vec3(0.0f, 1.0f, 0.0f);

// Scenery between the camera and what it looks at: the camera comes in front of it (this far in front), at once,
// and goes back out slowly when the way is clear again. Not closer to what it looks at than the nearest distance
constexpr float SceneryMargin         = 0.6f;
constexpr float NearestClearDistance  = 1.2f;
constexpr float ClearingMetersPerSecond = 6.0f;
// Small things (a weapon, a thrown bottle) don't hide a shot
constexpr float SmallestHidingSize    = 1.0f;

// One video plays at a time
VideoPlayer& GetVideo()
{
	static VideoPlayer video;
	return video;
}


glm::vec3 GetWorldPosition(EntityManager& entityManager, unsigned int entityID)
{
	if (const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID))
		return glm::vec3(world->matrix[3]);

	const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityID);
	return transform ? transform->position : glm::vec3(0.0f);
}

// A smooth curve through the points (Catmull-Rom): at 0 the first point, at 1 the last one
glm::vec3 PointOnPath(const std::vector<glm::vec3>& points, float along)
{
	if (points.size() == 1)
		return points.front();

	const float scaled  = glm::clamp(along, 0.0f, 1.0f) * (float)(points.size() - 1);
	const int   segment = glm::min((int)scaled, (int)points.size() - 2);
	const float t       = scaled - (float)segment;

	const glm::vec3& p1 = points[segment];
	const glm::vec3& p2 = points[segment + 1];
	const glm::vec3& p0 = segment > 0 ? points[segment - 1] : p1;
	const glm::vec3& p3 = segment + 2 < (int)points.size() ? points[segment + 2] : p2;

	const float t2 = t * t;
	const float t3 = t2 * t;
	return 0.5f * ((2.0f * p1) + (-p0 + p2) * t + (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3) * t2 + (-p0 + 3.0f * p1 - 3.0f * p2 + p3) * t3);
}

// The rotation of an entity that looks along 'forward' (its -Z axis) with +Y up (as the follow camera does)
glm::quat MakeRotationLookingAlong(const glm::vec3& forward)
{
	const glm::vec3 right = glm::normalize(glm::cross(forward, WorldUp));
	const glm::vec3 up    = glm::cross(right, forward);
	return glm::quat_cast(glm::mat3(right, up, -forward));
}

TransformComponent* FindActiveCamera(EntityManager& entityManager)
{
	for (CameraComponent& camera : entityManager.GetAllComponents<CameraComponent>())
	{
		if (camera.isActive)
			return entityManager.GetComponent<TransformComponent>(entityManager.GetEntityIDForComponent(camera));
	}
	return nullptr;
}

// Nobody fights while it plays: everyone stops where they stand, the player's keys are switched off
void HoldEveryone(EntityManager& entityManager, bool isHeld)
{
	for (CharacterControllerComponent& controller : entityManager.GetAllComponents<CharacterControllerComponent>())
	{
		controller.moveDirection    = glm::vec3(0.0f);
		controller.wantsToRun       = false;
		controller.isHeldByCutscene = isHeld && controller.isPlayerControlled;
	}
}

bool IsProjectileBody(EntityManager& entityManager, unsigned int entityID)
{
	unsigned int parentID = 0;
	return EntityHierarchy::TryGetParent(entityManager, entityID, parentID)
		&& entityManager.GetComponent<ProjectileComponent>(parentID) != nullptr;
}

// What a character holds or wears (a sword in his hand: the child of a model with bones) hides no shot, as the
// character himself doesn't (the king's greatsword swung across the line pulled the camera in front of him)
bool IsHeldByCharacter(EntityManager& entityManager, unsigned int entityID)
{
	unsigned int parentID = 0;
	if (!EntityHierarchy::TryGetParent(entityManager, entityID, parentID))
		return false;
	const ModelComponent* parentModel = entityManager.GetComponent<ModelComponent>(parentID);
	return parentModel && parentModel->modelData && parentModel->modelData->model && parentModel->modelData->model->HasBones();
}

// How far from 'target' towards 'camera' the view is free of scenery: the closest triangle of a visible model without
// bones (ruins, rubble, walls) on the line between them. A model the target is inside (a temple whose heart the camera
// looks at: the line leaves it instead of entering it) doesn't count, nor small things, the bodies of projectiles and
// what characters hold
// Where the camera of a cutscene looks: its entity, or the middle between it and 'lookAlsoAtEntity' (a two-shot)
bool TryGetLookAtPoint(EntityManager& entityManager, const CutsceneComponent& cutscene, glm::vec3& outPoint)
{
	unsigned int targetID = 0;
	if (!TryFindEntityByName(entityManager, cutscene.lookAtEntity, targetID))
		return false;
	glm::vec3 point = GetWorldPosition(entityManager, targetID);
	// (a bone of it: the head of a kneeling king is a metre lower than when he stands)
	glm::mat4 bone;
	if (!cutscene.lookAtBone.empty() && EntityHierarchy::TryGetBoneWorldTransform(entityManager, targetID, cutscene.lookAtBone, bone))
		point = glm::vec3(bone[3]);
	unsigned int secondID = 0;
	if (!cutscene.lookAlsoAtEntity.empty() && TryFindEntityByName(entityManager, cutscene.lookAlsoAtEntity, secondID))
		point = (point + GetWorldPosition(entityManager, secondID)) * 0.5f;
	outPoint = point + glm::vec3(0.0f, 1.0f, 0.0f) * cutscene.lookAtHeight;
	return true;
}

float GetClearDistance(EntityManager& entityManager, const glm::vec3& target, const glm::vec3& camera)
{
	const glm::vec3 toCamera = camera - target;
	const float wanted = glm::length(toCamera);
	if (wanted < 0.001f)
		return wanted;

	Ray ray;
	ray.origin    = target;
	ray.direction = toCamera / wanted;

	float clear = wanted;
	for (ModelComponent& model : entityManager.GetAllComponents<ModelComponent>())
	{
		if (!model.isVisible || !model.modelData || !model.modelData->model || model.modelData->model->HasBones())
			continue;

		const unsigned int entityID = entityManager.GetEntityIDForComponent(model);
		const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID);
		if (!world)
			continue;

		const Model& shape = *model.modelData->model;
		const glm::vec3 boundsMin = shape.GetLocalBoundsMin();
		const glm::vec3 boundsMax = shape.GetLocalBoundsMax();
		const OBB box = MakeWorldOBB(world->matrix, (boundsMin + boundsMax) * 0.5f, (boundsMax - boundsMin) * 0.5f);

		if (glm::length(box.halfExtents) * 2.0f < SmallestHidingSize || IsProjectileBody(entityManager, entityID)
		    || IsHeldByCharacter(entityManager, entityID))
			continue;

		float boxDistance = 0.0f;
		if (!RayIntersectsOBB(ray, box, boxDistance) || boxDistance >= clear)
			continue;

		// The triangles, in the model's own space (the direction keeps its length: the distance comes out in world units)
		const glm::mat4 toLocal = glm::inverse(world->matrix);
		const glm::vec3 localOrigin = glm::vec3(toLocal * glm::vec4(target, 1.0f));
		const glm::vec3 localDirection = glm::vec3(toLocal * glm::vec4(ray.direction, 0.0f));

		float hitDistance = 0.0f;
		bool  isEntering  = false;
		if (shape.RaycastTriangles(localOrigin, localDirection, hitDistance, isEntering) && isEntering && hitDistance < clear)
			clear = hitDistance;
	}
	return clear;
}

// The animation (once) on an entity: a character's special action, or straight on its Animator (a statue, a knight
// standing guard without Character Actions), staying on the last frame
// (a character acts it as a special action; one that is dead - nothing comes after death - and a crowd without Character
// Actions play it on their animator, holding its last frame: a fallen boss kneels, then falls on his face, and lies so)
void PlayAnimationOn(EntityManager& entityManager, unsigned int entityID, const std::string& animationName)
{
	if (entityManager.GetComponent<CharacterActionsComponent>(entityID)
	    && CharacterActionsSystem::PlaySpecial(entityManager, entityID, animationName))
		return;

	AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(entityID);
	const ModelComponent* model = entityManager.GetComponent<ModelComponent>(entityID);
	if (!animator || !model || !model->modelData)
		return;
	auto found = model->modelData->animations.find(animationName);
	if (found == model->modelData->animations.end())
		return;
	animator->animator.CrossFadeTo(&found->second, CrowdBlendSeconds, false);
	animator->currentAnimationName = animationName;
}

// The animation's first frame, held (see holdAnimationFirstFrame): played as the special action at once (no fading in
// from what it did before), standing still. False while the character can't play it yet (its model not loaded)
bool HoldFirstFrame(EntityManager& entityManager, const CutsceneComponent& cutscene)
{
	unsigned int actorID = 0;
	if (!TryFindEntityByName(entityManager, cutscene.animationEntity, actorID) || cutscene.animationName.empty()
	    || !CharacterActionsSystem::PlaySpecial(entityManager, actorID, cutscene.animationName))
		return false;

	AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(actorID);
	const ModelComponent* model = entityManager.GetComponent<ModelComponent>(actorID);
	if (animator && model && model->modelData)
	{
		auto found = model->modelData->animations.find(cutscene.animationName);
		if (found != model->modelData->animations.end())
			animator->animator.PlayAnimation(&found->second, false);
		animator->animator.SetPlaybackSpeed(0.0f);
	}
	return true;
}

// The held animation goes on (its time came, or the cutscene ended before it did)
void ReleaseHeldAnimation(EntityManager& entityManager, CutsceneComponent& cutscene)
{
	cutscene.isHoldingAnimation = false;
	unsigned int actorID = 0;
	if (!TryFindEntityByName(entityManager, cutscene.animationEntity, actorID))
		return;
	if (AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(actorID))
		animator->animator.SetPlaybackSpeed(1.0f);
}

// Where the points of a shot around an entity are placed now (see pointsAroundEntity): at it, turned to face the other
void PlacePointsAround(EntityManager& entityManager, CutsceneComponent& cutscene)
{
	cutscene.pointsOrigin   = glm::vec3(0.0f);
	cutscene.pointsRotation = glm::quat(1.0f, 0.0f, 0.0f, 0.0f);

	unsigned int aroundID = 0;
	if (cutscene.pointsAroundEntity.empty() || !TryFindEntityByName(entityManager, cutscene.pointsAroundEntity, aroundID))
		return;
	cutscene.pointsOrigin = GetWorldPosition(entityManager, aroundID);

	unsigned int towardID = 0;
	if (cutscene.pointsTowardEntity.empty() || !TryFindEntityByName(entityManager, cutscene.pointsTowardEntity, towardID))
		return;
	glm::vec3 toward = GetWorldPosition(entityManager, towardID) - cutscene.pointsOrigin;
	toward.y = 0.0f;
	if (glm::length(toward) > 0.001f)
		cutscene.pointsRotation = glm::angleAxis(std::atan2(toward.x, toward.z), WorldUp);
}

// The points the camera flies through, in the world
std::vector<glm::vec3> GetPoints(EntityManager& entityManager, unsigned int cutsceneID, const CutsceneComponent& cutscene)
{
	std::vector<glm::vec3> points;
	for (unsigned int childID : EntityHierarchy::GetChildren(entityManager, cutsceneID))
	{
		if (cutscene.pointsAroundEntity.empty())
		{
			points.push_back(GetWorldPosition(entityManager, childID));
			continue;
		}
		// (x is to the right looking along z: the turn takes z to the other entity, and its x to the left)
		const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(childID);
		const glm::vec3 local = transform ? transform->position : glm::vec3(0.0f);
		points.push_back(cutscene.pointsOrigin + cutscene.pointsRotation * glm::vec3(-local.x, local.y, local.z));
	}
	return points;
}

void PlaceCamera(EntityManager& entityManager, unsigned int cutsceneID, CutsceneComponent& cutscene, float deltaTime)
{
	TransformComponent* camera = FindActiveCamera(entityManager);
	if (!camera)
		return;

	std::vector<glm::vec3> points = GetPoints(entityManager, cutsceneID, cutscene);
	if (points.empty())
		return;

	// Eased: the camera starts and stops gently
	const float linear = glm::clamp(cutscene.seconds / cutscene.durationSeconds, 0.0f, 1.0f);
	const float along  = linear * linear * (3.0f - 2.0f * linear);
	glm::vec3 position = PointOnPath(points, along);

	glm::vec3 lookDirection = PointOnPath(points, glm::min(along + 0.02f, 1.0f)) - position;
	glm::vec3 target;
	if (TryGetLookAtPoint(entityManager, cutscene, target))
	{
		const float wanted = glm::length(position - target);

		// Scenery in the way: the camera comes in front of it at once, and back out gently
		const float clear = glm::max(GetClearDistance(entityManager, target, position) - SceneryMargin, NearestClearDistance);
		if (cutscene.clearDistance < 0.0f || clear < cutscene.clearDistance)
			cutscene.clearDistance = clear;
		else
			cutscene.clearDistance = glm::min(cutscene.clearDistance + ClearingMetersPerSecond * deltaTime, clear);

		if (wanted > cutscene.clearDistance && wanted > 0.001f)
			position = target + (position - target) * (cutscene.clearDistance / wanted);

		lookDirection = target - position;
	}

	if (glm::length(lookDirection) < 0.001f || std::abs(glm::normalize(lookDirection).y) > 0.999f)
		return;

	glm::quat rotation = MakeRotationLookingAlong(glm::normalize(lookDirection));

	// A beat's shake (see beatShake): the view trembles, dying away
	if (cutscene.beatShakeLeft > 0.0f)
	{
		const float strength = cutscene.beatShake * BeatShakeDegrees * (cutscene.beatShakeLeft / BeatShakeSeconds);
		const float t        = cutscene.seconds * BeatShakeSpeed;
		const glm::vec3 right = rotation * glm::vec3(1.0f, 0.0f, 0.0f);
		rotation = glm::angleAxis(glm::radians(strength * std::sin(t * 1.3f)), right)
		         * glm::angleAxis(glm::radians(strength * 0.7f * std::sin(t + 1.7f)), WorldUp) * rotation;
	}

	// Flying in from where the camera was (eased), instead of a cut
	if (cutscene.canBlend && cutscene.seconds < cutscene.blendInSeconds)
	{
		const float linearBlend = glm::clamp(cutscene.seconds / cutscene.blendInSeconds, 0.0f, 1.0f);
		const float blend = linearBlend * linearBlend * (3.0f - 2.0f * linearBlend);
		position = glm::mix(cutscene.blendFromPosition, position, blend);
		rotation = glm::slerp(cutscene.blendFromRotation, rotation, blend);
	}

	camera->position           = position;
	camera->rotationQuaternion = rotation;
	camera->SyncEulerFromQuaternion();
	camera->isDirty = true;
}

void Finish(EntityManager& entityManager, CutsceneComponent& cutscene)
{
	if (cutscene.isVideo)
		GetVideo().Close();

	SUNTA_ENGINE_LOG_INFO("Cutscene: finished after {0} s", cutscene.seconds);
	cutscene.isPlaying = false;
	GetSkipHold() = SkipHold();
	HoldEveryone(entityManager, false);

	if (cutscene.soundVoice != Audio::NoVoice)
		Audio::Stop(cutscene.soundVoice, SoundFadeOutSeconds);
	cutscene.soundVoice = Audio::NoVoice;

	// Skipped before its animation's time: the held first frame goes on (the king still rises, the player waits)
	if (cutscene.isHoldingAnimation)
		ReleaseHeldAnimation(entityManager, cutscene);

	// The game's camera goes on from where the cutscene left it, looking the same way (it jumped back to where it
	// had been: the scene ended behind the hero, the game started in front of him)
	const float fade = glm::max(cutscene.fadeSeconds, cutscene.chainFadeSeconds);
	if (!cutscene.isVideo)
	{
		if (const TransformComponent* camera = FindActiveCamera(entityManager))
		{
			unsigned int playerID = 0;
			const TransformComponent* player = CharacterControllerSystem::TryFindPlayer(entityManager, playerID)
				? entityManager.GetComponent<TransformComponent>(playerID) : nullptr;
			const bool endsFarInBlack = fade > 0.0f && player && glm::distance(camera->position, player->position) > FarHandOffDistance;
			if (!endsFarInBlack)
				FollowCameraSystem::TakeOverFrom(entityManager, camera->position, camera->rotationQuaternion, HandOffSeconds);
		}
	}

	// The game comes back out of the black - also when a later shot of a scene that faded in is skipped (it cut
	// straight to the game) - and the bars are gone at once under it (they slid out over the game, the HUD under them)
	if (fade > 0.0f)
	{
		HUDSystem::FlashScreen(glm::vec3(0.0f), fade);
		GetLetterbox().shown = 0.0f;
	}
}

// A skipped scene ends where its last shot does: the game's camera takes over from the pose the scene was made to hand
// on from (skipped in its first shot, it went on from wherever that shot was - behind a fog gate, the player inside)
void PlaceAtSceneEnd(EntityManager& entityManager, unsigned int cutsceneID, CutsceneComponent& cutscene)
{
	unsigned int       lastID = cutsceneID;
	CutsceneComponent* last   = &cutscene;
	for (int shot = 0; shot < 32 && !last->nextShot.empty(); ++shot)
	{
		unsigned int nextID = 0;
		if (!TryFindEntityByName(entityManager, last->nextShot, nextID))
			break;
		CutsceneComponent* next = entityManager.GetComponent<CutsceneComponent>(nextID);
		if (!next || next == last || next == &cutscene)
			break;
		last   = next;
		lastID = nextID;
	}

	// (its points around an entity placed where it is now, the camera at the end of the path without a shake)
	const float seconds = last->seconds;
	if (last != &cutscene)
		PlacePointsAround(entityManager, *last);
	last->seconds       = last->durationSeconds;
	last->clearDistance = -1.0f;
	last->beatShakeLeft = 0.0f;
	PlaceCamera(entityManager, lastID, *last, 0.0f);
	last->seconds = seconds;
}

// The next shot of the scene (see nextShot) follows this one at once: a cut. False when there is none
bool ContinueWithNextShot(EntityManager& entityManager, CutsceneComponent& cutscene)
{
	unsigned int nextID = 0;
	if (cutscene.nextShot.empty() || !TryFindEntityByName(entityManager, cutscene.nextShot, nextID))
		return false;
	CutsceneComponent* next = entityManager.GetComponent<CutsceneComponent>(nextID);
	if (!next || next == &cutscene)
		return false;

	// (its sound goes on under the next shot, unless that one has its own)
	unsigned int voice = cutscene.soundVoice;
	if (next->sound.empty())
		cutscene.soundVoice = Audio::NoVoice;

	next->hasPlayed = false;
	CutsceneSystem::Play(entityManager, nextID);
	next->fadeToBlackLeft = 0.0f;
	next->isContinuation  = true;
	next->chainFadeSeconds = glm::max(cutscene.chainFadeSeconds, cutscene.fadeSeconds);
	if (next->sound.empty() && voice != Audio::NoVoice)
	{
		next->soundVoice      = voice;
		next->hasStartedSound = true;
	}

	// A first frame held for the same animation of the same entity stays held into it
	if (cutscene.isHoldingAnimation)
	{
		if (next->animationEntity == cutscene.animationEntity && next->animationName == cutscene.animationName)
			next->isHoldingAnimation = true;
		else
			ReleaseHeldAnimation(entityManager, cutscene);
		cutscene.isHoldingAnimation = false;
	}
	return true;
}

}

void CutsceneSystem::Play(EntityManager& entityManager, unsigned int cutsceneEntityID)
{
	CutsceneComponent* cutscene = entityManager.GetComponent<CutsceneComponent>(cutsceneEntityID);
	if (!cutscene || cutscene->hasPlayed)
		return;


	SUNTA_ENGINE_LOG_INFO("Cutscene: '{0}' starts", GetEntityName(entityManager, cutsceneEntityID));

	// A shot started while another one plays is a cut: it takes the camera over at once (no frame of the game
	// between two shots of one scene). A video keeps playing under it
	for (CutsceneComponent& other : entityManager.GetAllComponents<CutsceneComponent>())
	{
		if (&other == cutscene || !other.isPlaying || other.isVideo)
			continue;
		if (other.soundVoice != Audio::NoVoice)
			Audio::Stop(other.soundVoice, SoundFadeOutSeconds);
		other.soundVoice = Audio::NoVoice;
		other.isPlaying  = false;
	}

	cutscene->isPlaying           = true;
	cutscene->hasPlayed           = true;
	cutscene->hasStartedAnimation = false;
	cutscene->isHoldingAnimation  = false;
	cutscene->hasStartedCrowdAnimation = false;
	cutscene->hasPlayedBeat       = false;
	cutscene->beatShakeLeft       = 0.0f;
	PlacePointsAround(entityManager, *cutscene);
	cutscene->isContinuation      = false;
	cutscene->chainFadeSeconds    = 0.0f;
	cutscene->seconds             = 0.0f;
	cutscene->clearDistance       = -1.0f;
	cutscene->wasAnswered         = false;
	// (opening the game it starts in the black: there is nothing to fade out of)
	cutscene->fadeToBlackLeft     = GetSecondsSinceStart() < OpeningSeconds ? 0.0f : cutscene->fadeSeconds;
	cutscene->hasStartedSound     = false;
	cutscene->pressProgress       = 0.0f;
	cutscene->pressPop            = 0.0f;

	// Where the camera is now: a cutscene with 'blendInSeconds' flies from here
	const TransformComponent* camera = FindActiveCamera(entityManager);
	cutscene->canBlend = camera != nullptr && cutscene->blendInSeconds > 0.0f;
	if (camera)
	{
		cutscene->blendFromPosition = camera->position;
		cutscene->blendFromRotation = camera->rotationQuaternion;
	}

	// A video that can't be opened leaves the camera cutscene (the error is in the log)
	cutscene->isVideo = !cutscene->videoFile.empty() && GetVideo().Open(VirtualFileSystem::Resolve(cutscene->videoFile));
	HoldEveryone(entityManager, true);
}

bool CutsceneSystem::PlayByName(EntityManager& entityManager, const std::string& name)
{
	unsigned int entityID = 0;
	if (!TryFindEntityByName(entityManager, name, entityID) || !entityManager.GetComponent<CutsceneComponent>(entityID))
		return false;

	Play(entityManager, entityID);
	return true;
}

std::vector<CutsceneSystem::ShotPath> CutsceneSystem::GetShotPaths(EntityManager& entityManager)
{
	std::vector<ShotPath> paths;
	for (CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
	{
		const unsigned int cutsceneID = entityManager.GetEntityIDForComponent(cutscene);
		ShotPath path;
		// (a shot around somebody is drawn where it would be placed now)
		if (!cutscene.isPlaying)
			PlacePointsAround(entityManager, cutscene);
		path.points = GetPoints(entityManager, cutsceneID, cutscene);
		if (path.points.empty())
			continue;

		constexpr int Steps = 24;
		for (int step = 0; step <= Steps; step++)
			path.curve.push_back(PointOnPath(path.points, static_cast<float>(step) / Steps));

		if (TryGetLookAtPoint(entityManager, cutscene, path.lookAt))
			path.hasLookAt = true;
		paths.push_back(std::move(path));
	}
	return paths;
}

bool CutsceneSystem::IsBetweenShots()
{
	// (and while the bars still slide out: the HUD came back over them, the scene not yet over)
	const Letterbox& letterbox = GetLetterbox();
	return letterbox.shown > 0.0f;
}

bool CutsceneSystem::IsSkipping()
{
	return GetSkipHold().isSkipping;
}

bool CutsceneSystem::IsPlaying(EntityManager& entityManager)
{
	for (const CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
	{
		if (cutscene.isPlaying)
			return true;
	}
	return false;
}

void CutsceneSystem::HoldLetterbox(bool isHeld)
{
	GetLetterbox().isHeld = isHeld;
}

void CutsceneSystem::Update(EntityManager& entityManager, float deltaTime)
{
	GetSecondsSinceStart() += glm::min(deltaTime, MaxStepSeconds);

	// The bars: in while a shot (not a video) plays or a script holds them, out a little after the last shot
	Letterbox& letterbox = GetLetterbox();
	bool isShotPlaying = false;
	for (const CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
		isShotPlaying = isShotPlaying || (cutscene.isPlaying && !cutscene.isVideo);

	const float step = glm::min(deltaTime, MaxStepSeconds) / BarFadeSeconds;
	letterbox.secondsWithout = isShotPlaying || letterbox.isHeld ? 0.0f : letterbox.secondsWithout + deltaTime;
	if (letterbox.secondsWithout <= 0.0f)
		letterbox.shown = glm::min(letterbox.shown + step, 1.0f);
	else if (letterbox.secondsWithout > BarLingerSeconds)
		letterbox.shown = glm::max(letterbox.shown - step, 0.0f);

	for (CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
	{
		if (!cutscene.isPlaying)
			continue;

		// The first frame of its animation, held from the very start (also under the fade to black)
		if (cutscene.holdAnimationFirstFrame && !cutscene.hasStartedAnimation && !cutscene.isHoldingAnimation && !cutscene.isVideo)
			cutscene.isHoldingAnimation = HoldFirstFrame(entityManager, cutscene);

		// First the game fades to black (everyone already waits): the cutscene itself hasn't started
		if (cutscene.fadeToBlackLeft > 0.0f)
		{
			cutscene.fadeToBlackLeft -= glm::min(deltaTime, MaxStepSeconds);
			continue;
		}

		if (!cutscene.hasStartedSound)
		{
			cutscene.hasStartedSound = true;
			if (!cutscene.sound.empty())
			{
				Audio::PlayOptions options;
				options.isStreamed = true;
				cutscene.soundVoice = Audio::Play(cutscene.sound, options);
			}
		}

		const unsigned int cutsceneID = entityManager.GetEntityIDForComponent(cutscene);
		// Its first frame: the points around an entity placed again, now that the world has moved this frame - a script
		// that moves the player and plays a shot in one go (a king brought into a room as a boss's fog closes) had them
		// placed where he stood before (Play reads the world positions of the frame before)
		if (cutscene.seconds <= 0.0f)
			PlacePointsAround(entityManager, cutscene);
		// A long frame (loading something) must not skip the cutscene
		cutscene.seconds += glm::min(deltaTime, MaxStepSeconds);

		// Skipped the frame before: the game has finished what it carried on under the scene (see IsSkipping), the
		// camera cuts to the scene's last pose and the game takes over from there
		SkipHold& skipHold = GetSkipHold();
		if (skipHold.isSkipping && !cutscene.isVideo)
		{
			PlaceAtSceneEnd(entityManager, cutsceneID, cutscene);
			Finish(entityManager, cutscene);
			continue;
		}

		// A moment the player answers: it holds at its end until the key (letters and digits are their characters)
		if (!cutscene.isVideo && !cutscene.waitForKey.empty())
		{
			const int key = std::toupper(static_cast<unsigned char>(cutscene.waitForKey.front()));
			const bool isPressed = InputBindings::IsKeyDown(key);

			// Many presses: each one adds, the tempo of 'pressWindowSeconds' is what keeps the progress from draining
			if (cutscene.waitPresses > 1)
			{
				const float window = glm::max(cutscene.pressWindowSeconds, 0.05f);
				cutscene.pressProgress = glm::max(cutscene.pressProgress - glm::min(deltaTime, MaxStepSeconds) / window, 0.0f);
				cutscene.pressPop = glm::max(cutscene.pressPop - glm::min(deltaTime, MaxStepSeconds) * PressPopFadePerSecond, 0.0f);
				if (isPressed)
				{
					cutscene.pressProgress += 1.0f;
					cutscene.pressPop = 1.0f;
					// Each press is felt: a jolt of the camera growing with the progress, and its sound
					const float part = cutscene.pressProgress / static_cast<float>(cutscene.waitPresses);
					FollowCameraSystem::Shake(entityManager, PressShake * (0.5f + part));
					if (!cutscene.pressSound.empty())
						Audio::Play(cutscene.pressSound);
				}
			}
			else if (isPressed)
				cutscene.pressProgress = 1.0f;

			if (cutscene.pressProgress >= static_cast<float>(cutscene.waitPresses))
			{
				// (done: a flash of the screen and a hard jolt)
				if (cutscene.waitPresses > 1)
					FollowCameraSystem::Shake(entityManager, PressShake * 2.0f);
				cutscene.wasAnswered = true;
				Finish(entityManager, cutscene);
				continue;
			}
			cutscene.seconds = glm::min(cutscene.seconds, cutscene.durationSeconds - 0.001f);
		}

		// The skip key held (see CutsceneComponent::skipHoldSeconds): let go, the hold starts again
		skipHold.holdSeconds = cutscene.skipHoldSeconds;
		const bool isKeyDown = InputBindings::IsKeyPressed(SkipKey);
		if (!isKeyDown)
		{
			skipHold.isArmed     = true;
			skipHold.heldSeconds = 0.0f;
		}
		else if (skipHold.isArmed && cutscene.canBeSkipped)
			skipHold.heldSeconds += glm::min(deltaTime, MaxStepSeconds);
		const bool isSkipped = cutscene.canBeSkipped && isKeyDown && skipHold.isArmed && skipHold.heldSeconds >= cutscene.skipHoldSeconds;

		if (cutscene.isVideo)
		{
			GetVideo().Update(deltaTime);
			if (isSkipped || GetVideo().IsFinished())
				Finish(entityManager, cutscene);
			continue;
		}

		if (!cutscene.hasStartedAnimation && cutscene.seconds >= cutscene.animationAtSeconds)
		{
			cutscene.hasStartedAnimation = true;

			// (held at its first frame until now: it just goes on)
			unsigned int actorID = 0;
			if (cutscene.isHoldingAnimation)
				ReleaseHeldAnimation(entityManager, cutscene);
			else if (TryFindEntityByName(entityManager, cutscene.animationEntity, actorID) && !cutscene.animationName.empty())
				PlayAnimationOn(entityManager, actorID, cutscene.animationName);
		}

		// Everyone of the crowd's name (a court kneeling)
		if (!cutscene.hasStartedCrowdAnimation && !cutscene.crowdAnimationEntity.empty() && cutscene.seconds >= cutscene.crowdAnimationAtSeconds)
		{
			cutscene.hasStartedCrowdAnimation = true;
			std::vector<unsigned int> crowd;
			for (TagComponent& tag : entityManager.GetAllComponents<TagComponent>())
			{
				if (tag.name == cutscene.crowdAnimationEntity)
					crowd.push_back(entityManager.GetEntityIDForComponent(tag));
			}
			for (unsigned int memberID : crowd)
				PlayAnimationOn(entityManager, memberID, cutscene.crowdAnimationName);
		}

		// The beat (see beatAtSeconds): a shake, a flash, sparks where the camera looks
		cutscene.beatShakeLeft = glm::max(cutscene.beatShakeLeft - glm::min(deltaTime, MaxStepSeconds), 0.0f);
		if (!cutscene.hasPlayedBeat && cutscene.seconds >= cutscene.beatAtSeconds)
		{
			cutscene.hasPlayedBeat = true;
			if (cutscene.beatShake > 0.0f)
				cutscene.beatShakeLeft = BeatShakeSeconds;
			if (cutscene.beatFlash > 0.0f)
				HUDSystem::FlashScreen(BeatFlashColor, BeatFlashSeconds, 0.0f, cutscene.beatFlash);
			glm::vec3 target;
			if (!cutscene.beatEffect.empty() && TryGetLookAtPoint(entityManager, cutscene, target))
				ParticleSystem::BurstAt(entityManager, cutscene.beatEffect, target, cutscene.beatEffectCount);
		}

		PlaceCamera(entityManager, cutsceneID, cutscene, deltaTime);

		// Skipped, the whole scene ends on the next frame (see IsSkipping); at its end the next shot follows (a cut)
		if (isSkipped)
		{
			skipHold.isSkipping = true;
			continue;
		}
		if (cutscene.seconds >= cutscene.durationSeconds && cutscene.waitForKey.empty()
		    && ContinueWithNextShot(entityManager, cutscene))
			continue;
		if (cutscene.seconds >= cutscene.durationSeconds)
			Finish(entityManager, cutscene);
	}
}

namespace
{

// The skip hint at the right of the lower bar (its top right here), a ring beside it filling while the key is held
void DrawSkipHint(const glm::vec2& topRight)
{
	if (DeveloperCheats::isHUDHidden)
		return;

	const auto pressText = InputBindings::Describe(SkipPressHint);
	const auto holdText = InputBindings::Describe(SkipHint);
	const SkipHold& hold = GetSkipHold();
	if (hold.holdSeconds <= 0.0f)
	{
		UIRenderer::DrawTextAt(pressText, topRight - glm::vec2(UIRenderer::MeasureText(pressText, HintHeight), 0.0f), HintHeight, HintColor);
		return;
	}
	const float     width    = UIRenderer::MeasureText(holdText, HintHeight);
	const glm::vec2 textLeft = topRight - glm::vec2(width, 0.0f);
	const float     held     = glm::clamp(hold.heldSeconds / hold.holdSeconds, 0.0f, 1.0f);

	UIRenderer::DrawTextAt(holdText, textLeft, HintHeight, glm::mix(HintColor, TitleColor, held));
	const glm::vec2 center = textLeft + glm::vec2(-SkipRingRadius - 8.0f, HintHeight * 0.5f);
	UIRenderer::DrawRing(center, SkipRingRadius, 2.0f, 1.0f, glm::vec4(glm::vec3(HintColor), 0.35f));
	if (held > 0.0f)
		UIRenderer::DrawRing(center, SkipRingRadius, 2.5f, held, TitleColor);
}

}

void CutsceneSystem::DrawBars(EntityManager& entityManager, const glm::vec2& screenSize, const glm::vec2& areaTopLeft, const glm::vec2& areaSize)
{
	for (const CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
		if (cutscene.isPlaying && cutscene.isVideo && cutscene.fadeToBlackLeft <= 0.0f)
			return;

	// The bars (see Letterbox), eased in and out
	const float shown = GetLetterbox().shown;
	const float bars  = shown * shown * (3.0f - 2.0f * shown) * BarHeight * areaSize.y;
	if (bars <= 0.0f)
		return;
	UIRenderer::Begin(screenSize);
	UIRenderer::DrawRectangle(areaTopLeft, glm::vec2(areaSize.x, bars), glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
	UIRenderer::DrawRectangle(areaTopLeft + glm::vec2(0.0f, areaSize.y - bars), glm::vec2(areaSize.x, bars), glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
	UIRenderer::End();
}

void CutsceneSystem::DrawOverlay(EntityManager& entityManager, const glm::vec2& screenSize, const glm::vec2& areaTopLeft, const glm::vec2& areaSize)
{
	// (the bars themselves: DrawBars, called before this, after a flash of the screen)
	const float shown = GetLetterbox().shown;
	const float bars  = shown * shown * (3.0f - 2.0f * shown) * BarHeight * areaSize.y;

	for (const CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
	{
		if (!cutscene.isPlaying || cutscene.fadeToBlackLeft > 0.0f)
			continue;

		// A video fills the game's area as much as it can without stretching, black around it
		if (cutscene.isVideo)
		{
			UIRenderer::Begin(screenSize);
			UIRenderer::DrawRectangle(areaTopLeft, areaSize, glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));

			const VideoPlayer& video = GetVideo();
			if (const Texture* frame = video.GetTexture())
			{
				const float scale = glm::min(areaSize.x / (float)video.GetWidth(), areaSize.y / (float)video.GetHeight());
				const glm::vec2 size = glm::vec2((float)video.GetWidth(), (float)video.GetHeight()) * scale;
				UIRenderer::DrawImage(areaTopLeft + (areaSize - size) * 0.5f, size, *frame);
			}

			if (cutscene.canBeSkipped)
				DrawSkipHint(areaTopLeft + glm::vec2(areaSize.x - SkipHintMargin, areaSize.y - 30.0f));

			UIRenderer::End();
			continue;
		}

		// The title fades out with the end of its shot
		const float out  = glm::clamp((cutscene.durationSeconds - cutscene.seconds) / BarFadeSeconds, 0.0f, 1.0f);
		const glm::vec2 bottomLeft = areaTopLeft + glm::vec2(0.0f, areaSize.y - bars);

		UIRenderer::Begin(screenSize);

		const float titleStart = cutscene.durationSeconds - cutscene.titleSeconds;
		if (!cutscene.title.empty() && cutscene.seconds >= titleStart && !DeveloperCheats::isHUDHidden)
		{
			const float fade = glm::clamp((cutscene.seconds - titleStart) / TitleFadeInSeconds, 0.0f, 1.0f) * out;
			UIRenderer::DrawTextCentered(cutscene.title, areaTopLeft + glm::vec2(areaSize.x * 0.5f, areaSize.y * 0.78f), TitleHeight,
				glm::vec4(glm::vec3(TitleColor), fade));
		}

		if (cutscene.canBeSkipped)
			DrawSkipHint(bottomLeft + glm::vec2(areaSize.x - SkipHintMargin, 8.0f));

		// What the player is asked to press, pulsing over the lower bar once the camera has come to rest
		if (!cutscene.waitForKey.empty() && !cutscene.waitPrompt.empty())
		{
			const float shownFor = cutscene.seconds - glm::max(cutscene.durationSeconds - 1.0f, 0.0f);
			const float pulse    = 0.75f + 0.25f * std::sin(cutscene.seconds * 5.0f);
			const float fadeIn   = glm::clamp(shownFor / 0.5f, 0.0f, 1.0f);
			UIRenderer::DrawTextCentered(InputBindings::Describe(cutscene.waitPrompt), areaTopLeft + glm::vec2(areaSize.x * 0.5f, areaSize.y * 0.86f),
				PromptHeight, glm::vec4(glm::vec3(TitleColor), fadeIn * pulse));

			// How far the presses got: a big round button with the key on it below the middle of the screen (in the
			// middle it covered the fighters), a ring around it filling up, the button popping with each press (a
			// quick-time event of an action game)
			if (cutscene.waitPresses > 1)
			{
				const float part   = glm::clamp(cutscene.pressProgress / static_cast<float>(cutscene.waitPresses), 0.0f, 1.0f);
				const float pop    = cutscene.pressPop * cutscene.pressPop;
				const float radius = areaSize.y * PressButtonRadiusOfHeight * (1.0f + 0.08f * pop);
				const glm::vec2 center = areaTopLeft + glm::vec2(areaSize.x * 0.5f, areaSize.y * 0.73f);
				const glm::vec4 gold = glm::vec4(glm::vec3(TitleColor), fadeIn);

				// (quiet colors: a dark translucent button, a thin gold ring, the key in gold - it only brightens a little)
				UIRenderer::DrawRing(center, radius * 1.18f, radius * 0.07f, 1.0f, glm::vec4(0.2f, 0.17f, 0.13f, 0.5f * fadeIn));
				UIRenderer::DrawRing(center, radius * 1.18f, radius * 0.08f, part, glm::vec4(glm::vec3(TitleColor), 0.85f * fadeIn));
				UIRenderer::DrawDisc(center, radius, glm::vec4(glm::vec3(0.08f, 0.07f, 0.06f) + glm::vec3(0.08f) * pop, 0.6f * fadeIn));
				std::string key = cutscene.waitForKey == " " ? std::string("SPACE") : cutscene.waitForKey;
				key = InputBindings::Describe(key);
				for (char& letter : key)
					letter = static_cast<char>(std::toupper(static_cast<unsigned char>(letter)));
				const float keyHeight = key.size() > 1 ? radius * 0.45f : radius * 0.9f;
				UIRenderer::DrawTextCentered(key, center + glm::vec2(0.0f, radius * 0.04f), keyHeight,
					glm::vec4(glm::vec3(TitleColor) * (0.85f + 0.15f * pop), 0.9f * fadeIn));
			}
		}

		UIRenderer::End();
	}

	// The fades (see fadeSeconds): the game into black before the cutscene, the cutscene out of it
	for (const CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
	{
		if (!cutscene.isPlaying || cutscene.fadeSeconds <= 0.0f)
			continue;

		// (out of the black at its start - not a shot that follows another one - and back into it over its last
		// seconds, unless another shot follows it or it waits for a key)
		const float fadeIn  = cutscene.isContinuation ? 0.0f : 1.0f - cutscene.seconds / cutscene.fadeSeconds;
		const bool  fadesOut = cutscene.nextShot.empty() && cutscene.waitForKey.empty() && !cutscene.isVideo;
		const float fadeOut = fadesOut ? (cutscene.seconds - (cutscene.durationSeconds - cutscene.fadeSeconds)) / cutscene.fadeSeconds : 0.0f;
		const float black = cutscene.fadeToBlackLeft > 0.0f ? 1.0f - cutscene.fadeToBlackLeft / cutscene.fadeSeconds
		                                                    : glm::max(fadeIn, fadeOut);
		if (black <= 0.0f)
			continue;

		UIRenderer::Begin(screenSize);
		UIRenderer::DrawRectangle(areaTopLeft, areaSize, glm::vec4(0.0f, 0.0f, 0.0f, glm::clamp(black, 0.0f, 1.0f)));
		UIRenderer::End();
	}
}

void CutsceneSystem::PrepareForPlay(EntityManager& entityManager)
{
	GetLetterbox() = Letterbox();
	GetSecondsSinceStart() = 0.0f;

	for (CutsceneComponent& cutscene : entityManager.GetAllComponents<CutsceneComponent>())
	{
		cutscene.isPlaying           = false;
		cutscene.hasPlayed           = false;
		cutscene.hasStartedAnimation = false;
		cutscene.isHoldingAnimation  = false;
		cutscene.seconds             = 0.0f;
	}
}

}
