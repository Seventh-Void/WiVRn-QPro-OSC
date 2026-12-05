// g++ -std=c++20 server/driver/test_lh_known_devices.cpp -o /tmp/t && /tmp/t
#undef NDEBUG
#include "lh_known_devices.h"
#include <cassert>
#include <chrono>

int main()
{
	namespace fs = std::filesystem;
	const auto dir = fs::temp_directory_path() / ("lh_known_" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
	int age = 0;
	auto record = [&](const char * name, const std::string & json) {
		fs::create_directories(dir / name);
		std::ofstream(dir / name / "config.json") << json;
		fs::last_write_time(dir / name / "config.json", fs::file_time_type::clock::now() - std::chrono::hours(++age));
	};
	record("lhr-1", R"({"device_serial_number":"LHR-1","device_class":"generic_tracker"})");
	record("lhr-2", R"({"device_serial_number":"LHR-2","device_class":"controller","model_number":"Knuckles Left","tracked_controller_role":"left_hand"})");
	record("lhr-3", R"({"device_serial_number":"LHR-3","device_class":"controller","model_number":"Knuckles Right","tracked_controller_role":"right_hand"})");
	record("lhr-4", R"({"device_serial_number":"LHR-4","device_class":"hmd","tracked_controller_role":null})");
	record("lhr-5", R"({"device_serial_number":"LHR-5","device_class":"controller","model_number":"Vive. Controller MV"})");
	record("lhr-6", "not json");
	record("lhr-7", R"({"device_serial_number":"LHR-7","device_class":"generic_tracker"})");

	assert(wivrn::lh_hotplug_list(dir, {"lhr-9", "lhr-2"}, {"lhr-7"}) == "LHR-1,LHR-2:left,LHR-3:right,LHR-9,");
	assert(wivrn::lh_hotplug_list(dir / "missing", {}, {}) == "");
	fs::remove_all(dir);
}
