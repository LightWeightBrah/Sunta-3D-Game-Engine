#include "Core/SuntaPreCompiled.h"
#include "MovingSurfaceSystem.h"

#include <unordered_map>
#include <unordered_set>

#include <glm/gtc/quaternion.hpp>

#include "CharacterControllerComponent.h"
#include "MovingSurfaceComponent.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Physics/CollisionShapes.h"
#include "Scene/EntityHierarchy.h"

namespace Sunta
{

namespace
{

// The feet may sink this far into the top face and still ride it (the physics leaves a body slightly inside)
constexpr float SinkAllowed = 0.3f;

// Past the face's edge this far the feet still count as on it (a foot over the edge)
constexpr float EdgeAllowance = 0.15f;

std::unordered_map<unsigned int, unsigned int> carriedBy;

// A character standing still stays where he stood on the surface (in its frame): pushed out of a tipped box every
// step, the physics slid him down its slope (a 6 degree rock slid the test king 0.6 m in a second)
struct Footing
{
	unsigned int surfaceID = 0;
	glm::vec3    localFeet = glm::vec3(0.0f);
};
std::unordered_map<unsigned int, Footing> footings;

// Farther from his footing than this he was moved by something else (a blow, a teleport): the footing is forgotten
constexpr float MostSlideHeld = 0.5f;

// Slower than this (m/s) and with no wish to move, a character stands still
constexpr float StandingSpeed = 0.3f;

// Which way of the box looks up the most: its axis (0, 1, 2) and the sign (+1: the +axis face is the top)
void FindTopFace(const OBB& box, int& outAxis, float& outSign, float& outUpness)
{
	outAxis   = 1;
	outSign   = 1.0f;
	outUpness = -1.0f;
	for (int axis = 0; axis < 3; axis++)
	{
		const float up = box.orientation[axis].y;
		if (std::abs(up) > outUpness)
		{
			outUpness = std::abs(up);
			outAxis   = axis;
			outSign   = up >= 0.0f ? 1.0f : -1.0f;
		}
	}
}

// How far the point is over the box's top face (negative: under it), or false when it isn't over the face at all
bool HeightOverTop(const OBB& box, int axis, float sign, const glm::vec3& point, float& outHeight)
{
	const glm::vec3 local = glm::transpose(box.orientation) * (point - box.center);
	for (int other = 0; other < 3; other++)
		if (other != axis && std::abs(local[other]) > box.halfExtents[other] + EdgeAllowance)
			return false;
	outHeight = sign * local[axis] - box.halfExtents[axis];
	return true;
}

// The turn about the up axis a world matrix change makes (radians)
float YawOf(const glm::mat4& change)
{
	const glm::vec3 turned = glm::mat3(change) * glm::vec3(0.0f, 0.0f, 1.0f);
	if (turned.x * turned.x + turned.z * turned.z < 1e-8f)
		return 0.0f;
	return std::atan2(turned.x, turned.z);
}

}

void MovingSurfaceSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (MovingSurfaceComponent& surface : entityManager.GetAllComponents<MovingSurfaceComponent>())
		surface.hasPrevious = false;
	carriedBy.clear();
	footings.clear();
}

void MovingSurfaceSystem::Carry(EntityManager& entityManager, float deltaTime)
{
	carriedBy.clear();
	std::unordered_set<unsigned int> carried;

	for (MovingSurfaceComponent& surface : entityManager.GetAllComponents<MovingSurfaceComponent>())
	{
		const unsigned int surfaceID = entityManager.GetEntityIDForComponent(surface);
		const WorldMatrixComponent*  world    = entityManager.GetComponent<WorldMatrixComponent>(surfaceID);
		const BoxColliderComponent*  collider = entityManager.GetComponent<BoxColliderComponent>(surfaceID);
		if (!world || !collider)
			continue;

		const glm::mat4 now = world->matrix;
		if (!surface.hasPrevious)
		{
			surface.previousWorld = now;
			surface.hasPrevious   = true;
			continue;
		}
		const glm::mat4 before = surface.previousWorld;
		surface.previousWorld  = now;

		// Where the box was: the feet are on it as it stood before it moved this frame
		const OBB box = MakeWorldOBB(before, collider->localOffset, collider->halfExtents);
		int   axis = 1;
		float sign = 1.0f, upness = 0.0f;
		FindTopFace(box, axis, sign, upness);
		if (upness < std::cos(glm::radians(glm::clamp(surface.walkableSlope, 0.0f, 89.0f))))
			continue;

		const glm::mat4 change = now * glm::inverse(before);
		const float yaw = surface.carriesTurn ? YawOf(change) : 0.0f;

		for (CharacterControllerComponent& controller : entityManager.GetAllComponents<CharacterControllerComponent>())
		{
			const unsigned int characterID = entityManager.GetEntityIDForComponent(controller);
			if (characterID == surfaceID || carried.count(characterID) != 0)
				continue;

			PhysicsBodyComponent*       body      = entityManager.GetComponent<PhysicsBodyComponent>(characterID);
			TransformComponent*         transform = entityManager.GetComponent<TransformComponent>(characterID);
			const WorldMatrixComponent* placed    = entityManager.GetComponent<WorldMatrixComponent>(characterID);
			if (!body || body->isKinematic || !transform || !placed)
				continue;
			unsigned int parentID = 0;
			if (EntityHierarchy::TryGetParent(entityManager, characterID, parentID))
				continue;

			const glm::vec3 feet = glm::vec3(placed->matrix[3]);
			float height = 0.0f;
			if (!HeightOverTop(box, axis, sign, feet, height) || height < -SinkAllowed || height > surface.stickMeters)
				continue;

			glm::vec3 moved = glm::vec3(change * glm::vec4(feet, 1.0f));

			// Standing still: where he stood on it, not where the physics slid him
			const bool isStanding = glm::length(controller.moveDirection) < 0.05f && !controller.isDrivenByAction
			                        && glm::length(glm::vec2(body->velocity.x, body->velocity.z)) < StandingSpeed;
			const auto footing = footings.find(characterID);
			if (isStanding && footing != footings.end() && footing->second.surfaceID == surfaceID)
			{
				// (along the face only: the height over it stays the physics' - held at the height he first stood at,
				// he sank into the box and was pushed out of its side)
				glm::vec3 local = footing->second.localFeet;
				local[axis] = glm::vec3(glm::inverse(now) * glm::vec4(moved, 1.0f))[axis];
				const glm::vec3 held = glm::vec3(now * glm::vec4(local, 1.0f));
				if (glm::length(held - moved) < MostSlideHeld)
					moved = held;
			}
			transform->position += moved - feet;
			// The fall the gravity built up against the box is spent (pushed out of a tipped top face every step, it
			// grew into a slide down its slope), and one standing still keeps no speed of his own
			body->velocity.y = std::max(body->velocity.y, 0.0f);
			if (isStanding)
				body->velocity.x = body->velocity.z = 0.0f;
			if (std::abs(yaw) > 1e-6f)
			{
				transform->rotationQuaternion = glm::normalize(glm::angleAxis(yaw, glm::vec3(0.0f, 1.0f, 0.0f)) * transform->rotationQuaternion);
				transform->SyncEulerFromQuaternion();
			}
			transform->isDirty = true;
			EntityHierarchy::UpdateWorldMatricesOf(entityManager, characterID);

			carried.insert(characterID);
			carriedBy[characterID] = surfaceID;
			if (!isStanding || footing == footings.end() || footing->second.surfaceID != surfaceID)
				footings[characterID] = { surfaceID, glm::vec3(glm::inverse(now) * glm::vec4(moved, 1.0f)) };
		}
	}
	// Off every surface: no footing kept for the next time he steps on one
	for (auto it = footings.begin(); it != footings.end();)
		it = carried.count(it->first) != 0 ? std::next(it) : footings.erase(it);
	(void)deltaTime;
}

unsigned int MovingSurfaceSystem::CarriedBy(unsigned int characterID)
{
	const auto found = carriedBy.find(characterID);
	return found != carriedBy.end() ? found->second : 0;
}

}
