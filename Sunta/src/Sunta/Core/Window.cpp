#include "SuntaPreCompiled.h"
#include "Window.h"

#include "Assert.h"

#if   defined(SUNTA_PLATFORM_WINDOWS)
    #include "Platform/Windows/WindowsWindow.h"
#elif defined(SUNTA_PLATFORM_LINUX)
    #include "Platform/Linux/LinuxWindow.h"
#elif defined(SUNTA_PLATFORM_MAC)
    #include "Platform/Mac/MacWindow.h"
#endif    

namespace Sunta
{

std::unique_ptr<Window> Window::CreateWindow(const std::string& title, int width, int height, bool fullscreen)
{
    #if   defined(SUNTA_PLATFORM_WINDOWS)
        return std::make_unique<WindowsWindow>(title, width, height, fullscreen);

    #elif defined(SUNTA_PLATFORM_LINUX)
        return std::make_unique<LinuxWindow>(title, width, height, fullscreen);

    #elif defined(SUNTA_PLATFORM_MAC)
        return std::make_unique<MacWindow>(title, width, height, fullscreen);

    #else
        SUNTA_ASSERT(false, "Unsupported platform! Sunta Engine does not support this platform yet.");
        return nullptr;

    #endif
}

}