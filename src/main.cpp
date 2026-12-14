#include "grid.hpp"
#include <fstream>
#include <iostream>
#include <filesystem>
#include <charconv>

static bool parse_costs(const std::string& arg, std::array<int,4>& costs) {
    const char *p=arg.data(), *end=p+arg.size();
    int previous=0;
    for (int& cost:costs) {
        auto r=std::from_chars(p,end,cost);
        if(r.ec!=std::errc() || cost<=previous || cost>1000) return false;
        previous=cost;
        p=r.ptr;
        if(&cost!=&costs.back() && (p==end || *p++!=',')) return false;
    }
    return p==end;
}

int main(int argc, char** argv) {
    using namespace ginger;
    const auto usage=[](){
        std::cerr << "Usage: gingergrid MAP.json PLAN.json [--pressure | --no-pressure]"
                     " [--max-soil N] [--yield-first] [--min-cost] [--costs B,Q,I,P] [--all-optima] [--verbose]\n"
                     "  --pressure      add 7x7 pressure-equipped iridium sprinklers\n"
                     "  --no-pressure   standard three types (default)\n"
                     "  --max-soil N    at most N Deluxe Retaining Soil tiles (default 0, cost 10 each)\n"
                     "  --yield-first   maximize crops before minimizing overlap\n"
                     "  --min-cost      minimize cost after crops and overlap, before count\n"
                     "  --costs B,Q,I,P enable cost and set 4 increasing integers, 1..1000\n"
                     "                  basic, quality, iridium, pressure (default 1,2,4,8)\n"
                     "  --all-optima    save all final ties (default: save one)\n"
                     "  All modes maximize same-type row/column pairs last, after waste.\n"
                     "  The last step searches all prior ties and can take exponential time.\n";
    };
    Rules rules;
    bool verbose=false, pressure_flag=false, custom=false, soil_flag=false;
    std::vector<std::string> paths;
    for(int i=1;i<argc;++i) {
        const std::string arg=argv[i];
        if(arg=="--help") { usage(); return 0; }
        if(arg=="--pressure" || arg=="--no-pressure") {
            if(pressure_flag) { usage(); return 2; }
            pressure_flag=true;
            rules.pressure=(arg=="--pressure");
        } else if(arg=="--max-soil" || arg.rfind("--max-soil=",0)==0) {
            if(soil_flag || (arg=="--max-soil" && ++i==argc)) {usage(); return 2;}
            soil_flag=true;
            const std::string value=arg=="--max-soil" ? argv[i] : arg.substr(11);
            const auto end=value.data()+value.size();
            auto r=std::from_chars(value.data(),end,rules.max_soil);
            if(r.ec!=std::errc() || r.ptr!=end) {
                std::cerr<<"--max-soil expects a nonnegative integer\n";
                return 2;
            }
        } else if(arg=="--yield-first") rules.yield_first=true;
        else if(arg=="--min-cost") rules.min_cost=true;
        else if(arg=="--costs") {
            if(custom || ++i==argc || !parse_costs(argv[i],rules.costs)) {usage(); return 2;}
            custom=rules.min_cost=true;
        } else if(arg=="--all-optima") rules.all_optima=true;
        else if(arg=="--verbose") verbose=true;
        else if(arg.rfind("-",0)==0) { usage(); return 2; }
        else paths.push_back(arg);
    }
    if(paths.size()!=2) { usage(); return 2; }
    try {
        namespace fs=std::filesystem;
        if(fs::exists(paths[1]) && fs::equivalent(paths[0],paths[1]))
            throw std::runtime_error("input and output must differ");
        std::ifstream input(paths[0]);
        if(!input) throw std::runtime_error("cannot open input");
        Grid g(Json::parse(input));
        Packing p(g,rules);
        auto plan=report(g,p,optimize(g,p,verbose));
        std::ofstream output;
        output.exceptions(std::ios::badbit|std::ios::failbit);
        output.open(paths[1]);
        // Dense proof trees contain many repeated coordinate triples.
        // Compact serialization has exactly the same JSON schema.
        const bool compact=rules.yield_first && rules.max_soil;
        output<<plan.dump(compact?-1:2)<<'\n';
        output.close();
        std::cout<<plan["summary"].dump()<<"\n";
    } catch(const std::exception& e) {
        std::cerr<<"gingergrid: "<<e.what()<<"\n";
        return 1;
    }
}
