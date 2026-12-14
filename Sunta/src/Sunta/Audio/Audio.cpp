#include "Core/SuntaPreCompiled.h"
#include "Audio.h"

#include <algorithm>
#include <chrono>
#include <cctype>
#include <filesystem>
#include <memory>
#include <random>
#include <set>
#include <unordered_map>
#include <vector>

#include <miniaudio/miniaudio.h>

#include "Core/Log.h"
#include "Core/VirtualFileSystem.h"

namespace Sunta
{

namespace
{

constexpr int ListenerIndex = 0;

// The sound files miniaudio can read (stb_vorbis adds .ogg)
const std::vector<std::string> SoundFileExtensions = { ".wav", ".ogg", ".flac", ".mp3" };

ma_engine engine;
bool      isAvailable = false;

// The playthrough's sound (SUNTA_RECORD_VIDEO=path.mp4: the sound goes to path.wav, 16-bit stereo)
std::FILE*  recordFile = nullptr;
ma_uint64   recordedFrames = 0;
float       recordStepSeconds = 0.0f; // the last step recorded: the music's ducking follows the recording's time
double      recordDebt = 0.0; // frames of sound owed to the next step (a step is rarely a whole number of them)
constexpr ma_uint32 RecordRate     = 48000;
constexpr ma_uint32 RecordChannels = 2;

void WriteWavHeader(std::FILE* file, ma_uint64 frames)
{
	const ma_uint32 dataBytes = (ma_uint32)(frames * RecordChannels * 2);
	auto put32 = [file](ma_uint32 v) { std::fwrite(&v, 4, 1, file); };
	auto put16 = [file](ma_uint16 v) { std::fwrite(&v, 2, 1, file); };
	std::fseek(file, 0, SEEK_SET);
	std::fwrite("RIFF", 1, 4, file); put32(36 + dataBytes); std::fwrite("WAVEfmt ", 1, 8, file);
	put32(16); put16(1); put16((ma_uint16)RecordChannels); put32(RecordRate); put32(RecordRate * RecordChannels * 2);
	put16((ma_uint16)(RecordChannels * 2)); put16(16);
	std::fwrite("data", 1, 4, file); put32(dataBytes);
}

std::unordered_map<Audio::VoiceID, std::unique_ptr<ma_sound>> voices;
Audio::VoiceID nextVoiceID = 1;
Audio::VoiceID musicVoice  = Audio::NoVoice;
float          musicVolume = 1.0f;

// The lines spoken over the music: while one plays the music glides down to musicDucking, then back up
std::set<Audio::VoiceID> duckingVoices;
float musicDucking  = 0.35f;
float musicDuckNow  = 1.0f;
std::chrono::steady_clock::time_point lastUpdate = std::chrono::steady_clock::now();

// The files of each folder used as a sound, found once
std::unordered_map<std::string, std::vector<std::string>> folderFiles;

// Each missing or unreadable file is reported once, not on every swing
std::set<std::string> reportedProblems;

std::mt19937 randomEngine(std::random_device{}());

ma_uint64 ToMilliseconds(float seconds)
{
	return (ma_uint64)(std::max(seconds, 0.0f) * 1000.0f);
}

void ReportOnce(const std::string& path, const std::string& problem)
{
	if (reportedProblems.insert(path).second)
		SUNTA_ENGINE_LOG_ERROR("Audio: {0} '{1}'", problem, path);
}

// A missing file is a wrong path in the scene, an existing one is in a format miniaudio can't read
void ReportUnreadable(const std::string& file)
{
	std::error_code errorCode;
	if (!std::filesystem::exists(file, errorCode))
		ReportOnce(file, "the sound file doesn't exist");
	else
		ReportOnce(file, "couldn't read the sound file (it must be .wav, .ogg, .flac or .mp3)");
}

bool IsSoundFile(const std::filesystem::path& file)
{
	std::string extension = file.extension().string();
	std::transform(extension.begin(), extension.end(), extension.begin(), [](unsigned char c) { return (char)std::tolower(c); });

	return std::find(SoundFileExtensions.begin(), SoundFileExtensions.end(), extension) != SoundFileExtensions.end();
}

// The sound files of the folder, sorted (the same order on every system)
const std::vector<std::string>& GetFolderFiles(const std::string& folder)
{
	auto found = folderFiles.find(folder);
	if (found != folderFiles.end())
		return found->second;

	std::vector<std::string> files;
	std::error_code errorCode;
	for (const auto& entry : std::filesystem::directory_iterator(folder, errorCode))
	{
		if (entry.is_regular_file() && IsSoundFile(entry.path()))
			files.push_back(entry.path().string());
	}

	std::sort(files.begin(), files.end());
	return folderFiles.emplace(folder, std::move(files)).first->second;
}

// Every real file the sound stands for: the file itself, or each sound file of the folder
std::vector<std::string> GetFiles(const std::string& sound)
{
	const std::string path = VirtualFileSystem::Resolve(sound);

	std::error_code errorCode;
	if (std::filesystem::is_directory(path, errorCode))
		return GetFolderFiles(path);

	return { path };
}

// The file to play this time: a folder gives one of its files at random. Empty when there is nothing to play
std::string ChooseFile(const std::string& sound)
{
	const std::vector<std::string> files = GetFiles(sound);
	if (files.empty())
	{
		ReportOnce(sound, "there are no sound files (.wav .ogg .flac .mp3) in the folder");
		return {};
	}

	if (files.size() == 1)
		return files.front();

	std::uniform_int_distribution<size_t> pick(0, files.size() - 1);
	return files[pick(randomEngine)];
}

float ChoosePitch(const Audio::PlayOptions& options)
{
	if (options.pitchVariation <= 0.0f)
		return options.pitch;

	std::uniform_real_distribution<float> variation(-options.pitchVariation, options.pitchVariation);
	return std::max(options.pitch + variation(randomEngine), 0.01f);
}

ma_uint32 GetSoundFlags(const Audio::PlayOptions& options)
{
	ma_uint32 flags = options.isStreamed ? MA_SOUND_FLAG_STREAM : MA_SOUND_FLAG_DECODE;
	if (!options.isSpatial)
		flags |= MA_SOUND_FLAG_NO_SPATIALIZATION;

	return flags;
}

void ApplyOptions(ma_sound& sound, const Audio::PlayOptions& options)
{
	ma_sound_set_volume(&sound, options.volume);
	ma_sound_set_pitch(&sound, ChoosePitch(options));
	ma_sound_set_looping(&sound, options.isLooping ? MA_TRUE : MA_FALSE);

	if (options.isSpatial)
	{
		ma_sound_set_position(&sound, options.position.x, options.position.y, options.position.z);
		ma_sound_set_min_distance(&sound, options.minDistance);
		ma_sound_set_max_distance(&sound, std::max(options.maxDistance, options.minDistance));
	}

	if (options.fadeInSeconds > 0.0f)
		ma_sound_set_fade_in_milliseconds(&sound, 0.0f, 1.0f, ToMilliseconds(options.fadeInSeconds));
}

ma_sound* FindVoice(Audio::VoiceID voice)
{
	auto found = voices.find(voice);
	return found != voices.end() ? found->second.get() : nullptr;
}

void FreeVoice(std::unique_ptr<ma_sound>& sound)
{
	ma_sound_uninit(sound.get());
	sound.reset();
}

}

namespace
{

bool IsMutedByEnvironment()
{
	const char* value = std::getenv("SUNTA_MUTE");
	return value && value[0] != 0 && value[0] != '0';
}

}

void Audio::Init()
{
	if (isAvailable)
		return;

	ma_engine_config config = ma_engine_config_init();
	const char* video = std::getenv("SUNTA_RECORD_VIDEO");
	const bool isRecording = video && *video;
	if (isRecording)
	{
		config.noDevice   = MA_TRUE;
		config.channels   = RecordChannels;
		config.sampleRate = RecordRate;
	}
	if (ma_engine_init(&config, &engine) != MA_SUCCESS)
	{
		SUNTA_ENGINE_LOG_WARNING("Audio: there is no sound device, the game plays without sound");
		return;
	}

	ma_engine_listener_set_world_up(&engine, ListenerIndex, 0.0f, 1.0f, 0.0f);
	isAvailable = true;

	// Automated test runs set SUNTA_MUTE=1: the game plays everything as usual, but nothing is heard
	// (the person at the computer may be listening to something else)
	if (isRecording)
	{
		const std::string wav = std::filesystem::path(video).replace_extension(".wav").string();
		recordFile = std::fopen(wav.c_str(), "wb");
		if (recordFile)
			WriteWavHeader(recordFile, 0);
		SUNTA_ENGINE_LOG_INFO("Audio: recording the sound to '{0}' (no sound device)", wav);
	}
	else if (IsMutedByEnvironment())
	{
		ma_engine_set_volume(&engine, 0.0f);
		SUNTA_ENGINE_LOG_INFO("Audio: muted (the environment variable SUNTA_MUTE is set)");
	}

	SUNTA_ENGINE_LOG_INFO("Audio: ready ({0} Hz, {1} channels)", ma_engine_get_sample_rate(&engine), ma_engine_get_channels(&engine));
}

void Audio::Shutdown()
{
	if (!isAvailable)
		return;

	for (auto& [voice, sound] : voices)
		FreeVoice(sound);
	voices.clear();
	musicVoice = NoVoice;

	if (recordFile)
	{
		WriteWavHeader(recordFile, recordedFrames);
		std::fclose(recordFile);
		recordFile = nullptr;
	}

	ma_engine_uninit(&engine);
	isAvailable = false;
}

bool Audio::IsAvailable()
{
	return isAvailable;
}

Audio::VoiceID Audio::Play(const std::string& sound, const PlayOptions& options)
{
	if (!isAvailable || sound.empty())
		return NoVoice;

	const std::string file = ChooseFile(sound);
	if (file.empty())
		return NoVoice;

	auto voice = std::make_unique<ma_sound>();
	if (ma_sound_init_from_file(&engine, file.c_str(), GetSoundFlags(options), nullptr, nullptr, voice.get()) != MA_SUCCESS)
	{
		ReportUnreadable(file);
		return NoVoice;
	}

	ApplyOptions(*voice, options);
	ma_sound_start(voice.get());

	const VoiceID voiceID = nextVoiceID++;
	voices.emplace(voiceID, std::move(voice));
	if (options.ducksMusic)
		duckingVoices.insert(voiceID);
	return voiceID;
}

void Audio::Stop(VoiceID voice, float fadeOutSeconds)
{
	ma_sound* sound = FindVoice(voice);
	if (!sound)
		return;

	// The voice is freed by Update once it is silent
	if (fadeOutSeconds > 0.0f)
		ma_sound_stop_with_fade_in_milliseconds(sound, ToMilliseconds(fadeOutSeconds));
	else
		ma_sound_stop(sound);
}

void Audio::StopAll()
{
	for (auto& [voice, sound] : voices)
		FreeVoice(sound);

	voices.clear();
	duckingVoices.clear();
	musicVoice = NoVoice;
}

bool Audio::IsPlaying(VoiceID voice)
{
	ma_sound* sound = FindVoice(voice);
	return sound && ma_sound_is_playing(sound);
}

void Audio::SetVolume(VoiceID voice, float volume)
{
	if (ma_sound* sound = FindVoice(voice))
		ma_sound_set_volume(sound, volume);
}

void Audio::SetPosition(VoiceID voice, const glm::vec3& position)
{
	if (ma_sound* sound = FindVoice(voice))
		ma_sound_set_position(sound, position.x, position.y, position.z);
}

void Audio::PlayMusic(const std::string& sound, float volume, float fadeSeconds)
{
	StopMusic(fadeSeconds);

	PlayOptions options;
	options.volume        = volume;
	options.isLooping     = true;
	options.isStreamed    = true;
	options.fadeInSeconds = fadeSeconds;

	musicVolume = volume;
	musicVoice  = Play(sound, options);
	if (ma_sound* music = FindVoice(musicVoice))
		ma_sound_set_volume(music, musicVolume * musicDuckNow);
}

void Audio::StopMusic(float fadeSeconds)
{
	Stop(musicVoice, fadeSeconds);
	musicVoice = NoVoice;
}

float Audio::GetMusicSeconds()
{
	ma_sound* sound = FindVoice(musicVoice);
	if (!sound)
		return -1.0f;

	float seconds = 0.0f;
	return ma_sound_get_cursor_in_seconds(sound, &seconds) == MA_SUCCESS ? seconds : -1.0f;
}

void Audio::SeekMusic(float seconds)
{
	ma_sound* sound = FindVoice(musicVoice);
	if (!sound)
		return;

	ma_sound_seek_to_second(sound, seconds > 0.0f ? seconds : 0.0f);
}

void Audio::SetMusicDucking(float volume)
{
	musicDucking = std::clamp(volume, 0.0f, 1.0f);
}

void Audio::SetListener(const glm::vec3& position, const glm::vec3& forward, const glm::vec3& up)
{
	if (!isAvailable)
		return;

	ma_engine_listener_set_position(&engine, ListenerIndex, position.x, position.y, position.z);
	ma_engine_listener_set_direction(&engine, ListenerIndex, forward.x, forward.y, forward.z);
	ma_engine_listener_set_world_up(&engine, ListenerIndex, up.x, up.y, up.z);
}

void Audio::Preload(const std::string& sound)
{
	if (!isAvailable || sound.empty())
		return;

	ma_resource_manager* resourceManager = ma_engine_get_resource_manager(&engine);

	for (const std::string& file : GetFiles(sound))
	{
		if (ma_resource_manager_register_file(resourceManager, file.c_str(), MA_RESOURCE_MANAGER_DATA_SOURCE_FLAG_DECODE) != MA_SUCCESS)
			ReportUnreadable(file);
	}
}

bool Audio::IsRecording()
{
	return recordFile != nullptr;
}

void Audio::RecordStep(float seconds, bool isWritten)
{
	if (!recordFile || !isAvailable)
		return;
	recordStepSeconds = seconds;
	recordDebt += (double)seconds * RecordRate;
	const ma_uint64 frames = (ma_uint64)recordDebt;
	recordDebt -= (double)frames;
	if (frames == 0)
		return;
	std::vector<float> mix((size_t)frames * RecordChannels);
	ma_uint64 read = 0;
	ma_engine_read_pcm_frames(&engine, mix.data(), frames, &read);
	if (!isWritten)
		return;
	std::vector<ma_int16> samples(mix.size(), 0);
	for (size_t i = 0; i < (size_t)read * RecordChannels; ++i)
		samples[i] = (ma_int16)std::clamp(mix[i] * 32767.0f, -32768.0f, 32767.0f);
	std::fwrite(samples.data(), sizeof(ma_int16), samples.size(), recordFile);
	recordedFrames += frames;
}

void Audio::Update()
{
	for (auto voice = voices.begin(); voice != voices.end(); )
	{
		if (ma_sound_is_playing(voice->second.get()))
		{
			++voice;
			continue;
		}

		duckingVoices.erase(voice->first);
		FreeVoice(voice->second);
		voice = voices.erase(voice);
	}

	// The music under the spoken lines: down quickly (0.25 s) as a line starts, back up slowly (1 s) after it
	const auto now = std::chrono::steady_clock::now();
	const float deltaTime = recordFile ? recordStepSeconds : std::min(std::chrono::duration<float>(now - lastUpdate).count(), 0.1f);
	lastUpdate = now;
	const float target = duckingVoices.empty() ? 1.0f : musicDucking;
	const float speed  = target < musicDuckNow ? 1.0f / 0.25f : 1.0f / 1.0f;
	musicDuckNow = target < musicDuckNow ? std::max(target, musicDuckNow - speed * deltaTime)
	                                     : std::min(target, musicDuckNow + speed * deltaTime);
	if (ma_sound* music = FindVoice(musicVoice))
		ma_sound_set_volume(music, musicVolume * musicDuckNow);
}

void Audio::SetPaused(bool paused)
{
	if (!isAvailable)
		return;

	if (paused)
		ma_engine_stop(&engine);
	else
		ma_engine_start(&engine);
}

}
