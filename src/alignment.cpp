#include "grid.hpp"
#include <algorithm>
#include <cstdint>
#include <limits>
#include <numeric>
#include "proof_math.hpp"
#include <iostream>

namespace ginger {
namespace {
using I = std::int64_t;
using Prices = std::map<Point,I>;
Prices read_prices(const Json& doc, const char* field) {
    Prices out;
    if(doc.contains(field)) for(const auto& row:doc.at(field))
        out.emplace(Point{row[0],row[1]},row[2].get<I>());
    return out;
}
I get(const Prices& price,Point p) {
    auto it=price.find(p);
    return it==price.end()?0:it->second;
}
struct Condition {
    std::string kind;
    bool site;
    Point center;
    int sign;
};

// A variable with reduced cost greater than the entire dual gap must be
// zero. A row whose price exceeds the gap cannot have even one unit of
// unused capacity. This also holds conditionally at a split-proof leaf.
struct Domain {
    std::vector<unsigned char> possible, required, exclusive;
    Domain(const Packing& p,bool full):possible(p.options.size(),full),
        required(p.cells.size(),!full),exclusive(p.cells.size(),!full){}
    void intersect(const Domain& d) {
        for(size_t i=0;i<possible.size();++i)possible[i]&=d.possible[i];
        for(size_t i=0;i<required.size();++i) {
            required[i]|=d.required[i];exclusive[i]|=d.exclusive[i];
        }
    }
    void include(const Grid& g,const Packing& p,const Json& d,int stage,int value,
                 const std::vector<Condition>& path) {
        const I scale=d.at("scale"),gap=plus_product(d.at("upper_numerator").get<I>(),scale,-value);
        if(gap<0)return; // This branch cannot achieve the fixed objective.
        const bool u=p.rules.yield_first;
        auto cells=read_prices(d,"cell_prices"),links=read_prices(d,"link_prices");
        auto centers=read_prices(d,"center_prices");
        auto locks=d.at("lock_prices").get<std::vector<I>>();
        locks.push_back(-scale);
        const auto branches=d.value("branch_prices",std::vector<I>{});
        const auto budget=d.value("soil_price",I{0});
        std::vector<I> price(p.cells.size());
        std::vector<unsigned char> forbidden(p.cells.size());
        for(size_t i=0;i<p.cells.size();++i) {
            const auto q=p.cells[i];
            const I a=get(cells,q),b=get(links,q);
            price[i]=u?-b:a;
            required[i]&=(a>gap);
            exclusive[i]&=(!u || b>gap);
            if(u) {
                I slack=plus_product(a,b,1);
                slack=plus_product(slack,locks[0],int(g.crops.count(q)));
                if(stage>=1)slack=plus_product(slack,locks[1],1);
                forbidden[i]=(slack>gap);
            }
        }
        for(size_t i=0;i<p.options.size();++i) {
            const auto& o=p.options[i];
            I slack=o.soil()?budget:0;
            if(u) {
                slack=plus_product(slack,get(centers,o.center),1);
                slack=plus_product(slack,locks[0],-int(!o.soil() && g.crops.count(o.center)));
                if(stage>=1)slack=plus_product(slack,locks[1],-int(o.cells.size()));
                if(stage>=2 && p.rules.min_cost)slack=plus_product(slack,locks[2],-p.rules.cost(o.kind));
                int n=p.rules.min_cost?3:2;
                if(stage>=n)slack=plus_product(slack,locks[n],-int(!o.soil()));
                if(stage>n)slack=plus_product(slack,locks[n+1],o.soil()?-1:1-int(o.cells.size()));
            } else {
                for(int j=0;j<=stage;++j)slack=plus_product(slack,locks[j],o.score[j]);
            }
            bool ok=true;
            for(int c:o.cells) {
                slack=plus_product(slack,price[c],1);
                if(forbidden[c])ok=false;
            }
            for(size_t j=0;j<path.size();++j) {
                const auto& b=path[j];
                if(b.kind==name(o.kind) && (!b.site || b.center==o.center))
                    slack=plus_product(slack,branches.at(j),b.sign);
            }
            if(slack<0)throw std::logic_error("negative alignment reduced cost");
            if(ok && slack<=gap)possible[i]=1;
        }
    }
    void collect(const Grid& g,const Packing& p,const Json& node,int j,int value,
                 std::vector<Condition>& path) {
        if(node.contains("dual")) {include(g,p,node.at("dual"),j,value,path);return;}
        Point q{};
        if(node.contains("center")) q={node.at("center")[0],node.at("center")[1]};
        for(int sign:{1,-1}) {
            path.push_back({node.at("kind").get<std::string>(),node.contains("center"),q,sign});
            collect(g,p,node.at(sign==1?"le":"gt"),j,value,path);
            path.pop_back();
        }
    }
    void reduce(const Grid& g,const Packing& p,const Result& r) {
        int j=0;
        for(const auto& s:r.stages) {
            Domain root(p,false);
            root.include(g,p,s.at("dual"),j,s.at("value").get<int>(),{});
            intersect(root);
            if(s.contains("split_proof")) {
                Domain leaves(p,false);
                std::vector<Condition> path;
                leaves.collect(g,p,s.at("split_proof"),j,s.at("value").get<int>(),path);
                intersect(leaves);
            }
            ++j;
        }
        if(!r.overlap)std::fill(exclusive.begin(),exclusive.end(),1);
    }
};

struct State {
    int devices=0, soil=0, crop=0, overlaps=0, capacity=0, cost=0, occupied=0;
    I pairs=0;
};

class Search {
    const Packing& p;
    Result& r;
    const int soilCap, field, targetCapacity;
    std::vector<int> candidates,needed,hits,degree,centers,lineX,lineY,xid,yid;
    std::vector<unsigned char> exclusive,crop;
    std::vector<std::vector<int>> at,block;
    std::vector<int> selected,disabled,trail;
    std::uint64_t nodes=0,total=0,winners=0;
    std::map<I,std::uint64_t> histogram;
    I best=-1;
    void remove(int i) {
        if(disabled[i])return;
        disabled[i]=1;
        trail.push_back(i);
        for(int q:p.options[i].cells)--degree[q];
    }
    void undo(size_t mark) {
        while(trail.size()>mark) {
            int i=trail.back();trail.pop_back();disabled[i]=0;
            for(int q:p.options[i].cells)++degree[q];
        }
    }
    void record(I score,std::uint64_t multiplicity=1) {
        if(multiplicity>std::numeric_limits<std::uint64_t>::max()-total)
            throw std::overflow_error("alignment histogram overflow");
        total+=multiplicity;
        histogram[score]+=multiplicity;
        if(score<best)return;
        if(score>best) {
            winners=0;best=score;
            r.alternatives.clear();
        }
        const bool first=(winners==0);
        winners+=multiplicity;
        if(first || p.rules.all_optima) {
            auto v=selected;
            std::sort(v.begin(),v.end());
            if(first)r.chosen=std::move(v);
            else r.alternatives.push_back(std::move(v));
        }
    }
    // With no devices left, every still available soil action adds one
    // crop, costs ten and affects neither the overlap nor the alignment.
    // Any subset of the required size meeting the locked totals is feasible.
    void finish_soil(const State& s,int left) {
        if(s.crop+left!=r.crops || s.overlaps!=r.overlap ||
           (p.rules.min_cost && s.cost+left*Rules::soil_cost!=r.cost))return;
        std::vector<int> available;
        for(int i:candidates)if(!disabled[i] && p.options[i].soil())available.push_back(i);
        const int m=int(available.size());
        if(m<left)return;
        const auto start=selected.size();
        if(!p.rules.all_optima) {
            // Divide out the denominator before multiplying to avoid
            // intermediate overflow when the binomial fits in 64 bits.
            std::uint64_t ways=1;
            for(int j=1;j<=std::min(left,m-left);++j) {
                const int factor=m-j+1, common=std::gcd(factor,j);
                ways/=j/common;
                if(ways>std::numeric_limits<std::uint64_t>::max()/(factor/common))
                    throw std::overflow_error("soil combination count exceeds 64 bits");
                ways*=factor/common;
            }
            selected.insert(selected.end(),available.begin(),available.begin()+left);
            record(s.pairs,ways);
            selected.resize(start);
            return;
        }
        std::vector<unsigned char> mask(m);
        std::fill_n(mask.begin(),left,1);
        do {
            for(int j=0;j<m;++j)if(mask[j])selected.push_back(available[j]);
            record(s.pairs);
            selected.resize(start);
        } while(std::prev_permutation(mask.begin(),mask.end()));
    }
    void search(State s) {
        ++nodes;
        const int n=r.count-s.devices, left=targetCapacity-s.capacity;
        const int nsoil=soilCap-s.soil;
        if(n<0 || nsoil<0 || s.overlaps>r.overlap || s.occupied>field-r.crops ||
           left<4*n || left>(p.rules.pressure?48:24)*n+nsoil ||
           left%4>nsoil || (p.rules.min_cost && s.cost>r.cost))return;
        if(!n && left) {finish_soil(s,left);return;}
        if(!n) {
            if(s.overlaps==r.overlap && s.crop==r.crops && (!p.rules.min_cost || s.cost==r.cost))
                record(s.pairs);
            return;
        }
        int q=-1,smallest=std::numeric_limits<int>::max();
        for(int cell:needed)if(!hits[cell] && degree[cell]<smallest) {
            q=cell;smallest=degree[cell];
            if(!smallest)return;
        }
        const auto start=trail.size();
        // First selected candidate at q makes each branch disjoint, even when
        // later choices are allowed to touch the same cell.
        const auto& order=q<0?candidates:at[q];
        for(int i:order) {
            if(disabled[i])continue;
            remove(i);
            const auto& o=p.options[i];
            if((o.soil()&&!nsoil) || (!o.soil()&&!n))continue;
            State next=s;
            next.capacity+=int(o.cells.size())-int(!o.soil());
            next.cost+=p.rules.cost(o.kind);
            if(o.soil())++next.soil;
            else {
                ++next.devices;
                next.crop-=crop[centers[i]];
                next.occupied+=crop[centers[i]];
                // Each earlier device of this type on the row or column
                // contributes exactly one new unordered pair.
                next.pairs+=lineX[xid[i]]+lineY[yid[i]];
                ++lineX[xid[i]];
                ++lineY[yid[i]];
            }
            for(int c:o.cells) {
                if(!hits[c]++)next.crop+=crop[c];
                else ++next.overlaps;
            }
            auto mark=trail.size();
            for(int j:block[i])remove(j);
            selected.push_back(i);
            search(next);
            selected.pop_back();
            undo(mark);
            for(int c:o.cells)--hits[c];
            if(!o.soil()) {--lineX[xid[i]];--lineY[yid[i]];}
        }
        undo(start);
    }
public:
    Search(const Grid& g,const Packing& pack,Result& result,const Domain& dom)
        :p(pack),r(result),soilCap(p.soil_limit),field(int(g.crops.size())),
         targetCapacity(r.crops+r.waste),hits(p.cells.size()),degree(p.cells.size()),
         centers(p.options.size()),xid(centers.size()),yid(centers.size()),exclusive(dom.exclusive),
         crop(p.cells.size()),at(p.cells.size()),block(centers.size()),disabled(centers.size()) {
        std::map<Point,int> cell;
        for(size_t c=0;c<p.cells.size();++c) {
            cell[p.cells[c]]=int(c);
            crop[c]=g.crops.count(p.cells[c])!=0;
            if(dom.required[c])needed.push_back(int(c));
        }
        std::map<std::pair<Kind,int>,int> xs,ys;
        for(size_t i=0;i<p.options.size();++i)if(dom.possible[i]) {
            const auto& o=p.options[i];
            candidates.push_back(int(i));
            centers[i]=cell.at(o.center);
            xid[i]=xs.emplace(std::make_pair(o.kind,o.center.x),int(xs.size())).first->second;
            yid[i]=ys.emplace(std::make_pair(o.kind,o.center.y),int(ys.size())).first->second;
            for(int c:o.cells) {at[c].push_back(int(i));++degree[c];}
        }
        lineX.resize(xs.size());lineY.resize(ys.size());
        for(int i:candidates) {
            const auto& o=p.options[i];
            for(int c:o.cells)for(int j:at[c]) {
                if(exclusive[c]||o.soil()||p.options[j].soil()||centers[i]==centers[j])
                    block[i].push_back(j);
            }
            auto& b=block[i];
            std::sort(b.begin(),b.end());
            b.erase(std::unique(b.begin(),b.end()),b.end());
        }
        std::sort(needed.begin(),needed.end(),[&](int a,int b){return degree[a]<degree[b];});
    }
    void run(bool verbose) {
        if(verbose)std::cerr<<"Alignment: "<<candidates.size()<<" candidates, "<<needed.size()<<" mandatory cells.\n";
        search(State{});
        if(!total)throw std::logic_error("empty alignment search");
        Json bins=Json::array();
        for(auto [v,ct]:histogram)bins.push_back({v,ct});
        r.alignment={{"objective","max_aligned_pairs"},{"value",best},{"before",total},
                     {"optimal",winners},{"histogram",bins},{"method","exhaustive"}};
        if(verbose)std::cerr<<"Alignment: "<<nodes<<" nodes, "<<total<<" feasible, "<<winners<<" best at "<<best<<".\n";
    }
};
}
void align_layouts(const Grid& g,const Packing& p,Result& r,bool verbose) {
    Domain dom(p,true);
    dom.reduce(g,p,r);
    Search(g,p,r,dom).run(verbose);
}
} // namespace ginger
