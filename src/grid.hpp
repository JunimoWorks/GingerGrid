#pragma once

#include <array>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>

namespace ginger {
using Json = nlohmann::json;
struct Point {
    int x, y;
    bool operator<(Point b) const { return y < b.y || (y == b.y && x < b.x); }
    bool operator==(Point b) const { return x == b.x && y == b.y; }
};
inline void to_json(Json& j, Point p) { j = Json::array({p.x,p.y}); }

struct Grid {
    Json input;
    std::set<Point> crops, sites;
    explicit Grid(const Json& doc);
};

enum class Kind { pressure_iridium, iridium, quality, basic, soil };
struct Rules {
    bool pressure=false;
    bool yield_first=false;
    bool min_cost=false, all_optima=false;
    unsigned long long max_soil=0;
    static constexpr int soil_cost=10;
    // User order: basic, quality, iridium, pressure-equipped iridium.
    std::array<int,4> costs{1,2,4,8};
    int cost(Kind k) const {return k==Kind::soil ? soil_cost : costs.at(3-static_cast<int>(k));}
    Kind largest() const { return pressure ? Kind::pressure_iridium : Kind::iridium; }
};
inline const char* name(Kind k) {
    if(k==Kind::soil) return "soil";
    if(k==Kind::pressure_iridium) return "pressure_iridium";
    return k == Kind::iridium ? "iridium" : k == Kind::quality ? "quality" : "basic";
}
std::vector<Point> footprint(Point p, Kind k);

struct Option {
    Point center;
    Kind kind;
    std::vector<int> cells;
    bool soil() const {return kind==Kind::soil;}
    // All stages maximize. Negate each quantity to be minimized.
    std::vector<int> score;
};

struct Packing {
    std::vector<Point> cells;
    std::vector<Option> options;
    Rules rules;
    int soil_limit=0; // Effective cap, clipped to the number of targets.
    int packing_rows() const {return int(cells.size())+(soil_limit>0);}
    Packing(const Grid& grid, Rules settings);
};

struct Result {
    std::vector<int> chosen;
    int crops=0, count=0, waste=0, cost=0;
    std::vector<std::vector<int>> alternatives;
    int overlap=0;
    Json stages = Json::array();
    Json alignment;
    std::vector<Point> witnesses;
};

void align_layouts(const Grid& g,const Packing& p,Result& r,bool verbose);
Result optimize(const Grid& grid, const Packing& problem, bool verbose);
Json report(const Grid& grid, const Packing& problem, const Result& result);
}  // namespace ginger
