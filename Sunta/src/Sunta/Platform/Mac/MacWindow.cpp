#include "Core/SuntaPreCompiled.h"
#include "MacWindow.h"
#include "MacOpenGLEditorGUIBackend.h"

namespace Sunta
{

MacWindow::MacWindow(const std::string& title, int width, int height, bool fullscreen)
	: implementation(title, width, height, fullscreen)
{
	
}

MacWindow::~MacWindow() = default;

void MacWindow::Update()
{
	implementation.Update();
}

void MacWindow::EnableMouseCursor(bool enabled)
{
	implementation.EnableMouseCursor(enabled);
}

void MacWindow::SetAsGraphicsTarget()
{
	implementation.SetAsGraphicsTarget();
}

void MacWindow::Show()
{
	implementation.Show();
}

void MacWindow::Hide()
{
	implementation.Hide();
}

void MacWindow::SetTitle(const std::string& title)
{
	implementation.SetTitle(title);
}

bool MacWindow::SetIcon(const std::string& imagePath)
{
	return implementation.SetIcon(imagePath);
}

void MacWindow::SetVSync(bool enabled)
{
	implementation.SetVSync(enabled);
}

void MacWindow::SetFullscreen(bool enabled)
{
	implementation.SetFullscreen(enabled);
}

void MacWindow::CenterOnScreen()
{
	implementation.CenterOnScreen();
}

void MacWindow::Maximize()
{
	implementation.Maximize();
}

std::unique_ptr<Sunta::EditorGUIBackend> MacWindow::CreateGUIBackend()
{
	return std::make_unique<MacOpenGLEditorGUIBackend>();
}

}
