#pragma once

#include <memory>

#include "Core/Window.h"
#include "Platform/GLFW/GLFWWindowImplementation.h"

namespace Sunta
{

class EditorGUIBackend;

class WindowsWindow : public Window
{
public:
	WindowsWindow(const std::string& title, int width, int height, bool fullscreen = false);
	virtual ~WindowsWindow();

	virtual void Update() override;
	virtual void EnableMouseCursor(bool enabled) override;
	virtual void SetAsGraphicsTarget() override;
	virtual void Show() override;
	virtual void Hide() override;
	virtual void SetTitle(const std::string& title) override;
	virtual bool SetIcon(const std::string& imagePath) override;
	virtual void SetVSync(bool enabled) override;
	virtual void SetFullscreen(bool enabled) override;
	virtual void CenterOnScreen() override;
	virtual void Maximize() override;

	virtual std::unique_ptr<EditorGUIBackend> CreateGUIBackend() override;

	virtual unsigned int GetWidth()  const override  { return implementation.GetWidth();        }
	virtual unsigned int GetHeight() const override  { return implementation.GetHeight();       }
	virtual void* GetNativeWindow()  const override  { return implementation.GetNativeWindow(); }

private:
	GLFWWindowImplementation implementation;

};

}