#pragma once

#include <string>
#include <vector>

namespace Sunta::InputBindings
{
	// A logical input is the key used by gameplay or Lua. Only the physical
	// input changes when the author or player chooses a different control.
	struct Binding
	{
		int logical;
		int physical;
		std::string label;
	};
	using Bindings = std::vector<Binding>;

	constexpr int MouseBase = 1024;
	const std::vector<int>& Codes();
	std::string Name(int code);
	Bindings EngineDefaults();
	Bindings ProjectDefaults();
	bool SaveProject(const Bindings& bindings);
	bool Assign(Bindings& bindings, int logical, int physical);

	void Load();
	const Bindings& List();
	int Capture();
	bool Rebind(int logical, int physical);
	bool Reset();
	std::string Describe(const std::string& text);

	bool IsKeyPressed(int logical);
	bool IsKeyDown(int logical);
	bool IsUnassignedKeyDown(int physicalKey);
	bool IsMouseButtonPressed(int button);
	bool IsMouseButtonDown(int button);
}
