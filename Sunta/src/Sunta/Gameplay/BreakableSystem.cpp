#include "Core/SuntaPreCompiled.h"
#include "BreakableSystem.h"

#include <random>
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>

#include "BreakableComponent.h"
#include "EntityName.h"
#include "Audio/AudioSystem.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Effects/ParticleSystem.h"
#include "Physics/CollisionShapes.h"
#include "Physics/SAT.h"

namespace Sunta
{

namespace
{

constexpr float Gravity = 9.8f;
// Of its speed a piece keeps this much up and this much along the ground at each bounce
constexpr float Bounce   = 0.3f;
constexpr float Friction = 0.55f;
// Slower than this on the ground it lies still
constexpr float RestSpeed = 0.4f;
constexpr int   EffectBurst = 18;

std::mt19937& Random()
{
	static std::mt19937 random(7u);
	return random;
}

float Between(float from, float to)
{
	return std::uniform_real_distribution<float>(from, to)(Random());
}

OBB GetBox(EntityManager& entityManager, unsigned int entityID, const BreakableComponent& breakable)
{
	const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID);
	const glm::mat4 matrix = world ? world->matrix : glm::mat4(1.0f);
	const glm::vec3 axisX = glm::vec3(matrix[0]);
	const glm::vec3 axisY = glm::vec3(matrix[1]);
	const glm::vec3 axisZ = glm::vec3(matrix[2]);
	const glm::vec3 scale = glm::vec3(glm::length(axisX), glm::length(axisY), glm::length(axisZ));

	OBB box;
	box.center      = glm::vec3(matrix * glm::vec4(breakable.localOffset, 1.0f));
	box.halfExtents = breakable.halfExtents * scale;
	box.orientation = glm::mat3(axisX / glm::max(scale.x, 1e-4f), axisY / glm::max(scale.y, 1e-4f), axisZ / glm::max(scale.z, 1e-4f));
	return box;
}

void Break(EntityManager& entityManager, unsigned int entityID, BreakableComponent& breakable, const OBB& box, const glm::vec3& from)
{
	breakable.isBroken = true;
	if (ModelComponent* model = entityManager.GetComponent<ModelComponent>(entityID))
		model->isVisible = false;
	if (entityManager.GetComponent<BoxColliderComponent>(entityID))
		entityManager.RemoveComponent<BoxColliderComponent>(entityID);

	breakable.groundY = box.center.y - box.halfExtents.y;
	if (const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityID))
		breakable.groundY = transform->position.y;

	glm::vec3 away = box.center - from;
	away.y = 0.0f;
	away = glm::length(away) > 0.01f ? glm::normalize(away) : glm::vec3(0.0f, 0.0f, 1.0f);

	const int count = glm::clamp(breakable.debrisCount, 0, BreakableComponent::MaxDebris);
	if (!breakable.debrisModel.empty())
	{
		for (int i = 0; i < count; ++i)
		{
			// Each piece starts somewhere in the box and flies out from its middle, most of them away from the blow
			const glm::vec3 inBox = glm::vec3(Between(-0.7f, 0.7f), Between(-0.6f, 0.8f), Between(-0.7f, 0.7f)) * box.halfExtents;
			const glm::vec3 start = box.center + box.orientation * inBox;
			glm::vec3 out = start - box.center;
			out.y = 0.0f;
			out = glm::length(out) > 0.01f ? glm::normalize(out) : away;
			const float speed = breakable.debrisSpeed * Between(0.5f, 1.0f);

			const unsigned int pieceID = entityManager.CreateEntity();
			entityManager.AddComponent<TagComponent>(pieceID).name = GetEntityName(entityManager, entityID) + " Piece";
			TransformComponent& transform = entityManager.AddComponent<TransformComponent>(pieceID, start);
			transform.rotation = glm::vec3(Between(-180.0f, 180.0f), Between(-180.0f, 180.0f), Between(-180.0f, 180.0f));
			transform.scale    = glm::vec3(breakable.debrisSize * Between(0.7f, 1.3f));
			transform.SyncQuaternionFromEuler();
			entityManager.AddComponent<WorldMatrixComponent>(pieceID);
			entityManager.AddComponent<ModelComponent>(pieceID, breakable.debrisModel);

			BreakableComponent::Piece piece;
			piece.entityID = pieceID;
			piece.velocity = glm::normalize(out * 0.6f + away) * speed + glm::vec3(0.0f, Between(1.5f, 4.0f), 0.0f);
			piece.spin     = glm::vec3(Between(-14.0f, 14.0f), Between(-8.0f, 8.0f), Between(-14.0f, 14.0f));
			breakable.pieces.push_back(piece);
		}
	}

	if (!breakable.effect.empty())
		ParticleSystem::BurstAt(entityManager, breakable.effect, box.center, EffectBurst);
	if (!breakable.sound.empty())
		AudioSystem::PlayAtEntity(entityManager, entityID, breakable.sound, breakable.soundVolume);

	SUNTA_ENGINE_LOG_INFO("Breakable: '{0}' breaks into {1} pieces", GetEntityName(entityManager, entityID), count);
}

}

void BreakableSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (BreakableComponent& breakable : entityManager.GetAllComponents<BreakableComponent>())
	{
		breakable.isBroken = false;
		breakable.pieces.clear();
	}
}

void BreakableSystem::HitBy(EntityManager& entityManager, const OBB& weaponBox, const glm::vec3& from)
{
	auto& all = entityManager.GetAllComponents<BreakableComponent>();
	if (all.empty())
		return;

	// (breaking creates the pieces' entities, which may move the components: first find them, then break them)
	std::vector<unsigned int> struck;
	for (BreakableComponent& breakable : all)
	{
		if (breakable.isBroken)
			continue;
		const unsigned int entityID = entityManager.GetEntityIDForComponent(breakable);
		if (Overlaps(weaponBox, GetBox(entityManager, entityID, breakable)))
			struck.push_back(entityID);
	}
	for (unsigned int entityID : struck)
	{
		if (BreakableComponent* breakable = entityManager.GetComponent<BreakableComponent>(entityID); breakable && !breakable->isBroken)
			Break(entityManager, entityID, *breakable, GetBox(entityManager, entityID, *breakable), from);
	}
}

void BreakableSystem::Update(EntityManager& entityManager, float deltaTime)
{
	if (deltaTime <= 0.0f)
		return;
	for (BreakableComponent& breakable : entityManager.GetAllComponents<BreakableComponent>())
	{
		for (BreakableComponent::Piece& piece : breakable.pieces)
		{
			if (piece.isResting)
				continue;
			TransformComponent* transform = entityManager.GetComponent<TransformComponent>(piece.entityID);
			if (!transform)
			{
				piece.isResting = true;
				continue;
			}
			piece.velocity.y -= Gravity * deltaTime;
			transform->position += piece.velocity * deltaTime;
			transform->rotationQuaternion = glm::normalize(glm::quat(piece.spin * deltaTime) * transform->rotationQuaternion);

			// (a piece lies on the ground by its middle: a little above it, by its size)
			const float floor = breakable.groundY + 0.03f * transform->scale.y;
			if (transform->position.y < floor)
			{
				transform->position.y = floor;
				if (piece.velocity.y < 0.0f)
					piece.velocity.y = -piece.velocity.y * Bounce;
				piece.velocity.x *= Friction;
				piece.velocity.z *= Friction;
				piece.spin *= Friction;
				if (glm::length(piece.velocity) < RestSpeed)
				{
					piece.isResting = true;
					// it settles flat (lying on its widest side), turned only around the up axis
					const float yaw = glm::eulerAngles(transform->rotationQuaternion).y;
					transform->rotationQuaternion = glm::quat(glm::vec3(0.0f, yaw, 0.0f));
				}
			}
			transform->SyncEulerFromQuaternion();
			transform->isDirty = true;
		}
	}
}

}
