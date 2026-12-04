#pragma once

#include <string>
#include <vector>

#include <glm/glm.hpp>

namespace Sunta
{

struct ModelData;

// How far a clip carries its character along the ground (a blow's step, a roll, a dodge), kept apart from the hips by
// the Blender tools (Tools/Blender/root_motion.py) and saved as '<model>_root.json' beside the model: meters from the
// clip's first frame along the character's own forward and right, one value per frame. The body stays on the capsule,
// and CharacterActionsSystem moves the capsule by this - the step of the body and of the character are one
struct RootCurve
{
	float              framesPerSecond = 30.0f;
	std::vector<float> forward;
	std::vector<float> right;

	// Where the clip has carried the character at 'progress' (0 to 1 of the clip): x forward, y right
	glm::vec2 Sample(float progress) const;
	glm::vec2 End() const { return Sample(1.0f); }
};

namespace RootMotion
{
	// Reads '<model file without extension>_root.json' if there is one (ResourceManager::LoadModel calls it)
	void Load(const ModelData* model, const std::string& modelPath);
	void Unload(const ModelData* model);

	// The clip's curve, or null when the clip doesn't carry the character (or the model has no root file)
	const RootCurve* Find(const ModelData* model, const std::string& clipName);
}

}
