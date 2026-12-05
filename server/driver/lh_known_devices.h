#pragma once

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <map>
#include <nlohmann/json.hpp>
#include <set>
#include <string>
#include <vector>

namespace wivrn
{
// The value of LH_HOTPLUG_TRACKERS: every tracker and Index controller SteamVR has
// recorded in `dir` (<Steam>/config/lighthouse), newest first, plus `extra` trackers.
// Entries are "SERIAL" for trackers, "SERIAL:left" or "SERIAL:right" for controllers.
inline std::string lh_hotplug_list(const std::filesystem::path & dir, const std::vector<std::string> & extra, const std::vector<std::string> & exclude)
{
	// the driver reports serials in upper case
	auto upper = [](std::string s) {
		for (char & c: s)
			c = std::toupper(static_cast<unsigned char>(c));
		return s;
	};

	std::set<std::string> seen;
	for (const auto & serial: exclude)
		seen.insert(upper(serial));

	std::multimap<std::filesystem::file_time_type, std::string, std::greater<>> known;
	std::error_code ec;
	for (const auto & entry: std::filesystem::directory_iterator(dir, ec))
	{
		const auto path = entry.path() / "config.json";
		const auto time = std::filesystem::last_write_time(path, ec);
		if (ec)
			continue;
		try
		{
			std::ifstream file(path);
			const auto json = nlohmann::json::parse(file);
			const std::string serial = upper(json.at("device_serial_number"));
			const std::string type = json.at("device_class");
			if (type == "generic_tracker")
				known.emplace(time, serial);
			else if (type == "controller" and json.value("model_number", "").starts_with("Knuckles"))
			{
				const std::string role = json.value("tracked_controller_role", "");
				if (role == "left_hand")
					known.emplace(time, serial + ":left");
				else if (role == "right_hand")
					known.emplace(time, serial + ":right");
			}
		}
		catch (const nlohmann::json::exception &)
		{
			// not a device record we understand
		}
	}

	std::string list;
	auto add = [&](const std::string & item) {
		if (seen.insert(item.substr(0, item.find(':'))).second)
			list += item + ',';
	};
	for (const auto & [time, item]: known)
		add(item);
	for (const auto & serial: extra)
		add(upper(serial));
	return list;
}
} // namespace wivrn
