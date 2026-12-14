#include "grid.hpp"
#include <algorithm>
#include <cstdint>
#include <iterator>

namespace ginger {
namespace {
int coordinate(const Json& n) {
    if(!n.is_number_integer() || n < -1000000 || n > 1000000)
        throw std::runtime_error("origin must contain bounded integers");
    return n.get<int>();
}
}

Grid::Grid(const Json& doc) : input(doc) {
    if(doc.at("schema") != "gingergrid.map.v1" || !doc.at("name").is_string())
        throw std::runtime_error("expected a named gingergrid.map.v1 map");
    const auto& origin = doc.at("origin");
    if(!origin.is_array() || origin.size()!=2)
        throw std::runtime_error("expected origin [x,y]");
    const int x0 = coordinate(origin[0]), y0 = coordinate(origin[1]);
    const auto& rows = doc.at("rows");
    if(!rows.is_array() || rows.empty() || rows.size()>512 || !rows[0].is_string())
        throw std::runtime_error("expected 1 to 512 rows");
    const auto width = rows[0].get_ref<const std::string&>().size();
    if(width==0 || width>512) throw std::runtime_error("expected width 1 to 512");
    int y=y0;
    for(const auto& row : rows) {
        const auto& s = row.get_ref<const std::string&>();
        if(s.size()!=width) throw std::runtime_error("ragged map");
        int x=x0;
        for(const char c : s) {
            const Point p{x++,y};
            if(c=='*' || c=='+') crops.insert(p);
            if(c=='*' || c=='.') sites.insert(p);
            if(c!='*' && c!='.' && c!='+' && c!='#')
                throw std::runtime_error("unknown cell, expected one of *+.#");
        }
        ++y;
    }
    if(crops.empty()) throw std::runtime_error("no target cells");
}

std::vector<Point> footprint(Point p, Kind k) {
    if(k==Kind::soil) return {p};
    const int r = k==Kind::pressure_iridium ? 3 : (k==Kind::iridium ? 2 : 1);
    std::vector<Point> cells;
    for(int y=-r;y<=r;++y)
        for(int x=-r;x<=r;++x)
            if(k!=Kind::basic || x==0 || y==0)
                cells.push_back({p.x+x,p.y+y});
    return cells;
}

Packing::Packing(const Grid& grid, Rules settings) : rules(settings) {
    std::map<Point,int> index;
    for(Point p : grid.sites) {
        for(Kind k : {Kind::pressure_iridium,Kind::iridium,Kind::quality,Kind::basic}) {
            if(k==Kind::pressure_iridium && !rules.pressure) continue;
            const auto shape = footprint(p,k);
            int benefit=0;
            for(Point q : shape)
                benefit += !(q==p) && grid.crops.count(q);
            // A zero-benefit option cannot improve any stage, even on a tie.
            if(!benefit) continue;
            const int waste = static_cast<int>(shape.size())-1-benefit;
            Option choice{p,k,{}, {benefit}};
            if(rules.min_cost) choice.score.push_back(-rules.cost(k));
            choice.score.insert(choice.score.end(),{-1,-waste});
            for(Point q : shape) {
                const auto [it,inserted] = index.emplace(q,static_cast<int>(cells.size()));
                if(inserted) cells.push_back(q);  // Include the full footprint beyond the input window.
                choice.cells.push_back(it->second);
            }
            options.push_back(std::move(choice));
        }
    }
    soil_limit=int(std::min<unsigned long long>(rules.max_soil,grid.crops.size()));
    if(soil_limit) {
        // A soil application is a singleton with no center, no spray and
        // no contribution to device count. This includes crop-only cells.
        for(Point q:grid.crops) {
            const auto [it,inserted]=index.emplace(q,int(cells.size()));
            if(inserted) cells.push_back(q);
            Option a{q,Kind::soil,{it->second},{1}};
            if(rules.min_cost) a.score.push_back(-Rules::soil_cost);
            a.score.insert(a.score.end(),{0,0});
            options.push_back(std::move(a));
        }
    }
}

static Json layout(const Grid& g,const Packing& problem,const Result& r,
                   const std::vector<int>& chosen) {
    std::set<Point> seen, covered, centers, occupied, dry, soil;
    std::map<Point,int> multiplicity;
    std::map<std::pair<Kind,int>,int> rows,cols;
    long long horizontal=0,vertical=0;
    Json placements=Json::array();
    Json counts={{"iridium",0},{"quality",0},{"basic",0},{"pressure_iridium",0}};
    int overlap=0,capacity=0,cost=0;
    for(int idx:chosen) {
        const auto& a=problem.options.at(idx);
        const Point p=a.center;
        if(a.soil()) {
            if(!g.crops.count(p) || !soil.insert(p).second) throw std::logic_error("invalid soil");
            continue;
        }
        if(!g.sites.count(p) || !centers.insert(p).second) throw std::logic_error("bad or duplicate center");
        horizontal+=rows[{a.kind,p.y}]++;
        vertical+=cols[{a.kind,p.x}]++;
        if(g.crops.count(p)) occupied.insert(p);
    }
    for(int idx:chosen) {
        const auto& s=problem.options.at(idx);
        cost+=problem.rules.cost(s.kind);
        if(s.soil()) continue;
        int gain=0, reaches=0;
        for(Point q:footprint(s.center,s.kind)) {
            if(!seen.insert(q).second) ++overlap;
            ++multiplicity[q];
            if(q==s.center) continue;
            ++capacity;
            if(g.crops.count(q) && !centers.count(q)) {
                ++reaches;
                if(covered.insert(q).second) ++gain;
            }
        }
        auto& n=counts.at(name(s.kind));
        n=n.get<int>()+1;
        placements.push_back({{"x",s.center.x},{"y",s.center.y},{"kind",name(s.kind)},
                              {"on_crop",bool(g.crops.count(s.center))},{"waters",gain},{"reaches",reaches}});
    }
    for(Point q:soil)
        if(seen.count(q)) throw std::logic_error("soil on a sprinkler or watered cell");
    if(int(soil.size())>problem.soil_limit) throw std::logic_error("soil budget exceeded");
    for(Point q:g.crops) if(!seen.count(q) && !soil.count(q)) dry.insert(q);
    const int waste=capacity-static_cast<int>(covered.size());
    if(static_cast<int>(covered.size()+soil.size())!=r.crops ||
       static_cast<int>(placements.size())!=r.count || waste!=r.waste || (problem.rules.min_cost && cost!=r.cost) ||
       overlap!=r.overlap || (!problem.rules.yield_first && overlap))
        throw std::logic_error("recount disagrees with optimization");
    int nozzles=counts.at("pressure_iridium").get<int>();
    int repeated=0;
    for(const auto& kv:multiplicity) repeated+=kv.second>1;
    Json summary={{"plantable",g.crops.size()},{"allowed_centers",g.sites.size()},
       {"candidates",problem.options.size()},{"watered_crops",covered.size()},
       {"sprinklers",placements.size()},{"by_kind",counts},{"on_crop",occupied.size()},
       {"off_crop",placements.size()-occupied.size()},{"unwatered",dry.size()},
       {"pressure_nozzles",nozzles},{"iridium_bodies",nozzles+counts.at("iridium").get<int>()},
       {"overlap",overlap},{"overlap_tiles",repeated},{"waste",waste},{"capacity",capacity},{"cost",cost}};
    Json doc={{"placements",placements},{"dry",dry},{"occupied",occupied}};
    if(problem.soil_limit) {
        doc["soil"]=soil;
        summary["soil_used"]=soil.size();
        summary["effective_crops"]=covered.size()+soil.size();
        summary["soil_cost"]=int(soil.size())*Rules::soil_cost;
        summary["sprinkler_cost"]=cost-int(soil.size())*Rules::soil_cost;
        summary["candidates"]=problem.options.size()-g.crops.size();
    }
    if(horizontal+vertical!=r.alignment.at("value").get<long long>())
        throw std::logic_error("alignment mismatch");
    summary["horizontal_pairs"]=horizontal;
    summary["vertical_pairs"]=vertical;
    summary["aligned_pairs"]=horizontal+vertical;
    doc["summary"]=summary;
    return doc;
}

Json report(const Grid& g,const Packing& problem,const Result& r) {
    auto doc=layout(g,problem,r,r.chosen);
    const auto& rules=problem.rules;
    Json order={"min_overlap","max_watered_crops","min_sprinklers","min_waste"};
    if(problem.soil_limit) order[1]="max_effective_crops";
    if(problem.rules.yield_first) std::swap(order[0],order[1]);
    if(rules.min_cost) order.insert(order.begin()+2,"min_cost");
    doc["schema"]="gingergrid.plan.v3";
    doc["map"]=g.input;
    doc["rules"]={{"pressure",rules.pressure},{"yield_first",rules.yield_first},
                  {"min_cost",rules.min_cost},{"costs",rules.costs}};
    if(problem.soil_limit) {
        doc["schema"]="gingergrid.plan.v4";
        doc["rules"]["max_soil"]=rules.max_soil;
        doc["rules"]["soil_cost"]=Rules::soil_cost;
    }
    order.push_back("max_aligned_pairs");
    doc["objective_order"]=order;
    doc["optimality"]={{"alignment",r.alignment},{"stages",r.stages},{"witnesses",r.witnesses},
                       {"overlap_allowed_upper_bound",g.crops.size()-r.witnesses.size()+std::min(r.witnesses.size(),size_t(problem.soil_limit))}};
    doc["alternatives"]=Json::array();
    for(const auto& v:r.alternatives) doc["alternatives"].push_back(layout(g,problem,r,v));
    doc["enumeration"]={{"complete",rules.all_optima},{"saved",1+r.alternatives.size()}};
    return doc;
}
} // namespace ginger
