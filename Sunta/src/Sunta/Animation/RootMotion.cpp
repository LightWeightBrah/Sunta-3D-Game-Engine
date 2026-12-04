#include "Core/SuntaPreCompiled.h"
#include "RootMotion.h"

#include <filesystem>
#include <fstream>
#include <map>
#include <nlohmann/json.hpp>

#include "Core/Log.h"

namespace Sunta
{

namespace
{
	std::map<const ModelData*, std::map<std::string, RootCurve>>& Curves()
	{
		static std::map<const ModelData*, std::map<std::string, RootCurve>> curves;
		return curves;
	}

	float SampleList(const std::vector<float>& values, float frame)
	{
		if (values.empty())
			return 0.0f;
		const float last = static_cast<float>(values.size() - 1);
		frame = glm::clamp(frame, 0.0f, last);
		const size_t below = static_cast<size_t>(frame);
		const size_t above = glm::min(below + 1, values.size() - 1);
		return glm::mix(values[below], values[above], frame - static_cast<float>(below));
	}
}

glm::vec2 RootCurve::Sample(float progress) const
{
	const size_t count = glm::max(forward.size(), right.size());
	if (count == 0)
		return glm::vec2(0.0f);
	const float frame = glm::clamp(progress, 0.0f, 1.0f) * static_cast<float>(count - 1);
	return glm::vec2(SampleList(forward, frame), SampleList(right, frame));
}

namespace RootMotion
{

void Load(const ModelData* model, const std::string& modelPath)
{
	std::filesystem::path path(modelPath);
	path.replace_filename(path.stem().string() + "_root.json");
	std::ifstream file(path);
	if (!file)
		return;

	try
	{
		const nlohmann::json root = nlohmann::json::parse(file);
		auto& clips = Curves()[model];
		const float fps = root.value("fps", 30.0f);
		for (const auto& [name, clip] : root.at("clips").items())
		{
			RootCurve curve;
			curve.framesPerSecond = fps;
			curve.forward = clip.value("forward", std::vector<float>{});
			curve.right   = clip.value("right", std::vector<float>{});
			clips[name] = std::move(curve);
		}
		SUNTA_ENGINE_LOG_INFO("RootMotion: {0} clips that carry the character from '{1}'", clips.size(), path.string());
	}
	catch (const std::exception& error)
	{
		SUNTA_ENGINE_LOG_ERROR("RootMotion: can't read '{0}': {1}", path.string(), error.what());
	}
}

void Unload(const ModelData* model)
{
	Curves().erase(model);
}

const RootCurve* Find(const ModelData* model, const std::string& clipName)
{
	auto found = Curves().find(model);
	if (found == Curves().end())
		return nullptr;
	auto clip = found->second.find(clipName);
	return clip == found->second.end() ? nullptr : &clip->second;
}

}

}
