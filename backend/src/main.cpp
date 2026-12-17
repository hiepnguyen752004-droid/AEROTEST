#include "aerotest/application.hpp"

#include <exception>
#include <iostream>
#include <string_view>
#include <vector>

int main(int argc, char* argv[]) {
    try {
        std::vector<std::string_view> arguments;
        for (int index = 1; index < argc; ++index) {
            arguments.emplace_back(argv[index]);
        }
        return aerotest::run_application(arguments, std::cout, std::cerr);
    } catch (const std::exception& error) {
        std::cerr << "Backend startup failed: " << error.what() << '\n';
        return 1;
    }
}
