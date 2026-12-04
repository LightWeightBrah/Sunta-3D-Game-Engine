#pragma once

namespace Sunta
{
	class EngineTime
	{
	public:
		static float deltaTime;
		static void	 Update();

		// Every frame's time is multiplied by this (1 = normal). A test script's "timescale 0.25" slows the whole game
		// down, its own time included, so frames saved one after another show a blow in slow motion
		static float timeScale;
	
	private:
		static float lastFrame;
	};
}