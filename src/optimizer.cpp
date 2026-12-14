#include "grid.hpp"
#include "proof_math.hpp"
#include <Highs.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numeric>
#include <limits>

namespace ginger {
namespace {

constexpr Scaled scale = 10000000;

// Avoid signed overflow in scaled proof arithmetic, including on large user maps.
Scaled scaled_price(double value) {
    if(!std::isfinite(value) || std::abs(value)>1.e10)
        throw std::overflow_error("dual price outside certificate range");
    return std::llround(value*scale);
}
void check(HighsStatus status) {
    if(status==HighsStatus::kError) throw std::runtime_error("HiGHS API error");
}

// All decision variables are nonnegative. Unit row capacities
// already bound every variable by one, so LP upper bounds are redundant.
HighsLp base_model(int nrows) {
    HighsLp lp;
    lp.sense_=ObjSense::kMaximize;
    lp.num_row_=nrows;
    lp.row_lower_.assign(nrows,-kHighsInf);
    lp.row_upper_.assign(nrows,1.);
    lp.a_matrix_.format_=MatrixFormat::kColwise;
    lp.a_matrix_.start_={0};
    return lp;
}

void entry(HighsLp& lp, int row, int value) {
    if(value) {
        lp.a_matrix_.index_.push_back(row);
        lp.a_matrix_.value_.push_back(value);
    }
}

void finish_column(HighsLp& lp, int cost) {
    ++lp.num_col_;
    lp.col_cost_.push_back(cost);
    lp.col_lower_.push_back(0.);
    lp.col_upper_.push_back(kHighsInf);
    lp.a_matrix_.start_.push_back(static_cast<HighsInt>(lp.a_matrix_.index_.size()));
}

struct Optimum {
    std::vector<int> selected;
    std::vector<double> dual;
    double lp_bound=0;
    bool mip=false;
};

Optimum solve(HighsLp lp,bool verbose) {
    Optimum opt;
    if(!lp.num_col_) return opt;
    Highs h;
    check(h.setOptionValue("output_flag",verbose));
    check(h.setOptionValue("threads",1));
    check(h.setOptionValue("random_seed",0));
    check(h.setOptionValue("mip_rel_gap",0.));
    check(h.setOptionValue("mip_abs_gap",0.));
    auto execute=[&](){
        check(h.passModel(lp));
        check(h.run());
        if(h.getModelStatus()!=HighsModelStatus::kOptimal)
            throw std::runtime_error("solver stopped before optimum");
    };
    execute();
    opt.lp_bound=h.getObjectiveValue();
    opt.dual=h.getSolution().row_dual;
    const auto fractional=[](double v){return std::abs(v-std::round(v))>1.e-7;};
    const auto& x=h.getSolution().col_value;
    if(std::any_of(x.begin(),x.end(),fractional)) {
        opt.mip=true;
        lp.integrality_.assign(lp.num_col_,HighsVarType::kInteger);
        lp.col_upper_.assign(lp.num_col_,1.);
        execute();
    }
    double recomputed=0;
    const auto& final_x=h.getSolution().col_value;
    for(int i=0;i<lp.num_col_;++i) {
        double v=final_x[i];
        if(std::min(std::abs(v),std::abs(v-1.))>1.e-5)
            throw std::runtime_error("nonbinary optimum");
        if(v>0.5) {
            opt.selected.push_back(i);
            recomputed+=lp.col_cost_[i];
        }
    }
    if(std::abs(recomputed-h.getObjectiveValue())>1.e-4)
        throw std::runtime_error("objective rounding mismatch");
    return opt;
}

// A binary split on an integer count. The two children have disjoint,
// exhaustive predicates. The optional center restricts it to a single choice.
struct Split {
    Kind kind;
    bool single=false;
    Point point{};
    int sign=1, threshold=0;
    int coefficient(const Option& a) const {
        return a.kind==kind && (!single || a.center==point) ? sign : 0;
    }
    int rhs() const {return sign>0 ? threshold : -threshold-1;}
};

// Turn floating row prices into an exact feasible integer-scaled dual.
// A deficit can always be repaired by raising one cell price. Raising it
// cannot break another column because footprint coefficients are nonnegative.
Json certificate(const Packing& p, int stage, const std::vector<int>& best,
                 const std::vector<double>& dual,const std::vector<Split>& path={}) {
    const int n=static_cast<int>(p.cells.size());
    std::vector<Scaled> prices(n,0), locks(stage,0);
    Scaled budget=p.soil_limit ? std::max<Scaled>(0,scaled_price(dual.at(n))) : 0;
    if(!p.options.empty()) {
        for(int i=0;i<n;++i)
            prices[i]=std::max<Scaled>(0,scaled_price(dual.at(i)));
        for(int j=0;j<stage;++j) locks[j]=scaled_price(dual.at(p.packing_rows()+j));
    }
    std::vector<Scaled> branches;
    for(size_t i=0;i<path.size();++i)
        branches.push_back(std::max<Scaled>(0,scaled_price(dual.at(p.packing_rows()+stage+i))));
    for(const auto& a:p.options) {
        Scaled deficit=scale*a.score[stage]-(a.soil()?budget:0);
        for(int i:a.cells) deficit=plus_product(deficit,prices[i],-1);
        for(int j=0;j<stage;++j) deficit=plus_product(deficit,locks[j],-a.score[j]);
        for(size_t i=0;i<path.size();++i)
            deficit=plus_product(deficit,branches[i],-path[i].coefficient(a));
        if(deficit>0) prices[a.cells.front()]=plus_product(prices[a.cells.front()],deficit,1);
    }
    Json nonzero=Json::array();
    Scaled bound=plus_product(0,budget,p.soil_limit);
    for(auto v:prices) bound=plus_product(bound,v,1);
    for(int i=0;i<n;++i)
        if(prices[i]) nonzero.push_back({p.cells[i].x,p.cells[i].y,prices[i]});
    for(int j=0;j<stage;++j) bound=plus_product(bound,locks[j],best[j]);
    for(size_t i=0;i<path.size();++i) bound=plus_product(bound,branches[i],path[i].rhs());
    Json cert={{"scale",scale},{"cell_prices",std::move(nonzero)},{"lock_prices",locks},
            {"upper_numerator",bound},{"tight",bound>=scale*best[stage] && bound<scale*(best[stage]+1)}};
    if(p.soil_limit) cert["soil_price"]=budget;
    if(!path.empty()) {
        cert["branch_prices"]=branches;
        cert.erase("tight"); // A leaf can have a bound below the global optimum.
    }
    return cert;
}

// If the root LP is loose, try to supply a small independently checkable
// split proof. A deadline on proof size affects neither the MIP nor its score.
// Each leaf bounds the same objective under all its ancestor inequalities.
Json split_proof(const Packing& p,int stage,const std::vector<int>& best,
                 std::vector<Split>& path,int& remaining) {
    if(--remaining<0) return nullptr;
    const int n=p.packing_rows();
    auto lp=base_model(n);
    lp.row_upper_.back()=p.soil_limit;
    for(int i=0;i<stage;++i) {
        lp.row_lower_.push_back(best[i]);
        lp.row_upper_.push_back(best[i]);
        ++lp.num_row_;
    }
    for(const auto& edge:path) {
        lp.row_lower_.push_back(-kHighsInf);
        lp.row_upper_.push_back(edge.rhs());
        ++lp.num_row_;
    }
    for(const auto& a:p.options) {
        for(int i:a.cells) entry(lp,i,1);
        if(a.soil()) entry(lp,n-1,1);
        for(int i=0;i<stage;++i) entry(lp,n+i,a.score[i]);
        for(size_t i=0;i<path.size();++i)
            entry(lp,n+stage+int(i),path[i].coefficient(a));
        finish_column(lp,a.score[stage]);
    }
    // Penalized slacks give even empty branches a feasible relaxation.
    // Removing these extra columns leaves a valid dual for the original LP.
    for(int i=n;i<lp.num_row_;++i) {
        entry(lp,i,-1);
        finish_column(lp,-100000);
        if(i<n+stage) {
            entry(lp,i,1);
            finish_column(lp,-100000);
        }
    }
    Highs h;
    h.setOptionValue("output_flag",false);
    h.setOptionValue("threads",1);
    h.setOptionValue("random_seed",0);
    if(h.passModel(lp)==HighsStatus::kError || h.run()==HighsStatus::kError ||
       h.getModelStatus()!=HighsModelStatus::kOptimal) return nullptr;
    const auto& solution=h.getSolution();
    if(!path.empty()) {
        auto cert=certificate(p,stage,best,solution.row_dual,path);
        if(cert.at("upper_numerator").get<Scaled>()<scale*(best[stage]+1))
            return Json{{"dual",std::move(cert)}};
    }
    const auto& x=solution.col_value;
    Split edge{Kind::soil};
    bool found=false;
    for(Kind k:{Kind::soil,Kind::basic,Kind::quality,Kind::iridium,Kind::pressure_iridium}) {
        double count=0;
        for(size_t i=0;i<p.options.size();++i)
            if(p.options[i].kind==k) count+=x[i];
        if(std::abs(count-std::round(count))>1.e-5) {
            edge.kind=k;
            edge.threshold=int(std::floor(count));
            found=true;
            break;
        }
    }
    if(!found) {
        double distance=1.e-6;
        for(size_t i=0;i<p.options.size();++i) {
            const double d=std::min(x[i],1.-x[i]);
            if(d>distance) {
                distance=d;
                edge={p.options[i].kind,true,p.options[i].center,1,0};
                found=true;
            }
        }
    }
    if(!found) return nullptr;
    Json node={{"kind",name(edge.kind)},{"threshold",edge.threshold}};
    if(edge.single) node["center"]=edge.point;
    for(int sign:{1,-1}) {
        edge.sign=sign;
        path.push_back(edge);
        auto branch=split_proof(p,stage,best,path,remaining);
        path.pop_back();
        if(branch.is_null()) return nullptr;
        node[sign>0?"le":"gt"]=std::move(branch);
    }
    return node;
}

// Even with overlaps, a witness cannot be watered from off the field. No on-field
// center (counting the center itself) can account for two selected witnesses.
// Thus every witness forces one distinct lost crop: a dry tile or a device.
std::vector<Point> find_witnesses(const Grid& g,Kind largest,bool verbose) {
    std::map<Point,int> on_field;
    for(Point p:g.sites)
        if(g.crops.count(p)) on_field.emplace(p,static_cast<int>(on_field.size()));
    HighsLp lp=base_model(static_cast<int>(on_field.size()));
    std::vector<Point> forced,cols;
    for(Point t:g.crops) {
        std::vector<int> touching;
        bool outside=false;
        for(Point c:footprint(t,largest)) {
            if(!g.sites.count(c)) continue;
            if(!g.crops.count(c)) {outside=true; break;}
            touching.push_back(on_field.at(c));
        }
        if(outside) continue;
        if(touching.empty()) { forced.push_back(t); continue; }
        for(int i:touching) entry(lp,i,1);
        finish_column(lp,1);
        cols.push_back(t);
    }
    for(int i:solve(std::move(lp),verbose).selected) forced.push_back(cols.at(i));
    std::sort(forced.begin(),forced.end());
    return forced;
}
// Optional crop-first mode. x chooses devices and y marks the union of
// their full footprints (including centers). The first two objectives make
// y exact: first on target cells, then everywhere else.
struct UnionModel {
    using Score=std::vector<int>;
    std::vector<Score> score;
    std::map<Point,int> centers;
    int n;
    bool budget;
    explicit UnionModel(const Grid& g,const Packing& p,bool omit_cost=false):n(static_cast<int>(p.cells.size())),budget(p.soil_limit>0) {
        for(const auto& a:p.options) {
            centers.emplace(a.center,2*n+static_cast<int>(centers.size()));
            int area=static_cast<int>(a.cells.size());
            Score v{-int(!a.soil() && g.crops.count(a.center)),-area};
            if(p.rules.min_cost && !omit_cost) v.push_back(-p.rules.cost(a.kind));
            v.push_back(a.soil()?0:-1);
            v.push_back(a.soil()?-1:1-area);
            score.push_back(std::move(v));
        }
        for(Point q:p.cells) {
            Score v{int(g.crops.count(q)),1};
            v.resize(p.rules.min_cost && !omit_cost?5:4,0);
            score.push_back(std::move(v));
        }
    }
    int rows() const {return 2*n+static_cast<int>(centers.size())+int(budget);}

    HighsLp build(const Packing& p,const Score& best,int stage) const {
        // First n inequalities: y[q] - sum(x touching q) <= 0.
        // Then y[q] <= 1 and one unit-capacity row per distinct center.
        auto lp=base_model(rows());
        if(budget) lp.row_upper_.back()=p.soil_limit;
        std::fill_n(lp.row_upper_.begin(),n,0.);
        for(int i=0;i<stage;++i) {
            lp.row_lower_.push_back(best[i]);
            lp.row_upper_.push_back(best[i]);
            ++lp.num_row_;
        }
        for(size_t j=0;j<score.size();++j) {
            if(j<p.options.size()) {
                const auto& a=p.options[j];
                for(int i:a.cells) entry(lp,i,-1);
                entry(lp,centers.at(a.center),1);
                if(a.soil()) entry(lp,rows()-1,1);
            } else {
                int i=static_cast<int>(j-p.options.size());
                entry(lp,i,1);
                entry(lp,n+i,1);
            }
            for(int i=0;i<stage;++i) entry(lp,rows()+i,score[j][i]);
            finish_column(lp,stage==static_cast<int>(best.size())?0:score[j][stage]);
        }
        return lp;
    }

    Json proof(const Packing& p,const Score& best,int stage,const std::vector<double>& dual,
               const std::vector<Split>& path={}) const {
        std::vector<Scaled> price(rows()),locks(stage);
        if(!score.empty()) {
            for(int i=0;i<rows();++i)
                price[i]=std::max<Scaled>(0,scaled_price(dual.at(i)));
            for(int i=0;i<stage;++i) locks[i]=scaled_price(dual.at(rows()+i));
        }
        std::vector<Scaled> branches;
        for(size_t i=0;i<path.size();++i)
            branches.push_back(std::max<Scaled>(0,scaled_price(dual.at(rows()+stage+i))));
        // Repair only unit rows, never the signed linking inequalities.
        for(size_t j=0;j<score.size();++j) {
            Scaled need=scale*score[j][stage];
            for(int i=0;i<stage;++i) need=plus_product(need,locks[i],-score[j][i]);
            int unit;
            if(j<p.options.size()) {
                const auto& a=p.options[j];
                for(int i:a.cells) need=plus_product(need,price[i],1);
                if(a.soil()) need=plus_product(need,price.back(),-1);
                for(size_t i=0;i<path.size();++i)
                    need=plus_product(need,branches[i],-path[i].coefficient(a));
                unit=centers.at(a.center);
            } else {
                int i=static_cast<int>(j-p.options.size());
                need=plus_product(need,price[i],-1);
                unit=n+i;
            }
            price[unit]=std::max(price[unit],need);
        }
        auto emit=[&](Json& out,Point q,int i) {
            if(price[i]) out.push_back({q.x,q.y,price[i]});
        };
        Json links=Json::array(),cells=Json::array(),sites=Json::array();
        for(int i=0;i<n;++i) {
            emit(links,p.cells[i],i);
            emit(cells,p.cells[i],n+i);
        }
        for(const auto& kv:centers) emit(sites,kv.first,kv.second);
        Scaled ub=0;
        for(int i=n;i<rows();++i) ub=plus_product(ub,price[i],budget && i==rows()-1?p.soil_limit:1);
        for(int i=0;i<stage;++i) ub=plus_product(ub,locks[i],best[i]);
        for(size_t i=0;i<path.size();++i) ub=plus_product(ub,branches[i],path[i].rhs());
        Json cert={{"scale",scale},{"cell_prices",cells},{"center_prices",sites},{"link_prices",links},
                {"lock_prices",locks},{"upper_numerator",ub},
                {"tight",ub>=scale*best[stage] && ub<scale*(best[stage]+1)}};
        if(budget) cert["soil_price"]=price.back();
        if(!path.empty()) {
            cert["branch_prices"]=branches;
            cert.erase("tight");
        }
        return cert;
    }
};

// Reuse the simplex basis as one binary choice is fixed and then released.
// A penalized slack keeps each child solvable even if its locks are infeasible.
// Deleting the slack columns preserves all dual inequalities that we check.
Json union_tree(const UnionModel& model,const Packing& p,const std::vector<int>& best,int stage) {
    Highs h;
    h.setOptionValue("output_flag",false);
    h.setOptionValue("threads",1);
    h.setOptionValue("random_seed",0);
    auto lp=model.build(p,best,stage);
    // For large footprints, direct the search toward a violation c >= c*+1.
    // With r = negative_overlap, use c + w*r in this auxiliary LP only.
    // The game objectives and the integer search are never reweighted.
    const int weight=p.rules.pressure && stage>1 ? 128 : 0;
    const HighsInt hurdle=lp.num_row_;
    if(weight) {
        lp.row_lower_[model.rows()+1]=-kHighsInf;
        lp.row_upper_[model.rows()+1]=kHighsInf;
        for(size_t i=0;i<model.score.size();++i)
            lp.col_cost_[i]+=weight*model.score[i][1];
    }
    if(h.passModel(lp)==HighsStatus::kError) return nullptr;
    if(weight) {
        std::vector<HighsInt> idx;
        std::vector<double> vals;
        for(size_t i=0;i<model.score.size();++i) if(model.score[i][stage]) {
            idx.push_back(i);
            vals.push_back(-model.score[i][stage]);
        }
        const double minus=-1.;
        check(h.addRow(-kHighsInf,-best[stage]-1,HighsInt(idx.size()),idx.data(),vals.data()));
        check(h.addCol(-100000.,0,kHighsInf,1,&hurdle,&minus));
    }
    int remaining=511;
    std::vector<Split> path;
    auto visit=[&](auto& recurse)->Json {
        if(--remaining<0 || h.run()==HighsStatus::kError ||
           h.getModelStatus()!=HighsModelStatus::kOptimal) return nullptr;
        const auto& sol=h.getSolution();
        if(!path.empty() && h.getObjectiveValue()<best[stage]+1.+weight*best[1]) {
            auto dual=sol.row_dual;
            if(weight) {
                // The multiplier of -c <= -c*-1 is a. Remove that row and
                // shift the r lock by -w, then divide the prices by 1+a.
                // proof() repairs rounding against the ORIGINAL objective.
                const double norm=1.+std::max(0.,dual[hurdle]);
                dual.erase(dual.begin()+hurdle);
                dual[model.rows()+1]-=weight;
                for(auto& x:dual)x/=norm;
            }
            auto d=model.proof(p,best,stage,dual,path);
            if(d.at("upper_numerator").get<Scaled>()<scale*(best[stage]+1))
                return Json{{"dual",std::move(d)}};
        }
        // A split on a fractional center is exhaustive for binary devices.
        double distance=1.e-6;
        HighsInt col=-1;
        for(size_t i=0;i<p.options.size();++i) {
            const double x=sol.col_value.at(i);
            // Prioritize fractional on-field centers when 7x7 blocks are legal.
            const double dist=std::min(x,1.-x)*(p.rules.pressure && model.score[i][0]<0?500.:1.);
            if(dist>distance) { col=HighsInt(i); distance=dist; }
        }
        if(col<0) return nullptr;
        const auto& a=p.options.at(col);
        Json node={{"kind",name(a.kind)},{"center",a.center},{"threshold",0}};
        const HighsInt row=h.getNumRow(), slack=h.getNumCol();
        const auto parent=h.getBasis();
        for(int sign:{1,-1}) {
            Split edge{a.kind,true,a.center,sign,0};
            const double coefficient=sign,minus=-1.;
            check(h.addRow(-kHighsInf,edge.rhs(),1,&col,&coefficient));
            check(h.addCol(-10000.,0,kHighsInf,1,&row,&minus));
            path.push_back(edge);
            auto branch=recurse(recurse);
            path.pop_back();
            if(branch.is_null()) return nullptr;
            check(h.deleteRows(row,row));
            check(h.deleteCols(slack,slack));
            check(h.setBasis(parent));
            node[sign>0?"le":"gt"]=std::move(branch);
        }
        return node;
    };
    return visit(visit);
}

// A dual bound derived without fixing material cost remains valid when
// cost is fixed. Insert a zero for that equality in each leaf.
void restore_cost_lock(Json& tree) {
    if(tree.contains("dual")) {
        auto& locks=tree.at("dual").at("lock_prices");
        locks.insert(locks.begin()+2,0);
    } else {
        restore_cost_lock(tree.at("le"));
        restore_cost_lock(tree.at("gt"));
    }
}

Json union_certificate(const Grid& g,const Packing& p,const UnionModel& model,
                       const std::vector<int>& best,int stage) {
    if(p.rules.min_cost && p.rules.pressure && stage>2) {
        auto relaxed=best;
        relaxed.erase(relaxed.begin()+2);
        auto proof=union_tree(UnionModel(g,p,true),p,relaxed,stage-1);
        if(!proof.is_null()) {
            restore_cost_lock(proof);
            return proof;
        }
    }
    return union_tree(model,p,best,stage);
}

Result optimize_union(const Grid& g,const Packing& p,bool verbose) {
    const UnionModel model(g,p);
    UnionModel::Score best(p.rules.min_cost?5:4);
    Result result;
    std::vector<std::string> objectives={"watered_crops","negative_overlap","negative_count","negative_capacity"};
    if(p.soil_limit) {
        objectives[0]="effective_crops";
        objectives.back()="negative_capacity_plus_soil";
    }
    if(p.rules.min_cost) objectives.insert(objectives.begin()+2,"negative_cost");
    const int stages=static_cast<int>(best.size());
    for(int s=0;s<stages;++s) {
        auto sol=solve(model.build(p,best,s),verbose);
        result.chosen.clear();
        UnionModel::Score check(stages);
        for(int i:sol.selected) {
            if(static_cast<size_t>(i)<p.options.size()) result.chosen.push_back(i);
            for(int j=0;j<=s;++j) check[j]+=model.score.at(i)[j];
        }
        for(int j=0;j<s;++j) if(check[j]!=best[j]) throw std::logic_error("union objective lock failed");
        best[s]=check[s];
        result.stages.push_back({{"objective",objectives[s]},{"value",best[s]},
            {"lp_upper_bound",sol.lp_bound},{"method",sol.mip?"MIP":"integral_LP"},
            {"solver_status","optimal"},{"dual",model.proof(p,best,s,sol.dual)}});
    }
    if(p.soil_limit) {
        for(int j=0;j<stages;++j) {
            auto& record=result.stages.at(j);
            if(record.at("dual").at("tight").get<bool>()) continue;
            auto proof=union_certificate(g,p,model,best,j);
            if(!proof.is_null()) record["split_proof"]=std::move(proof);
        }
    }
    // Given fixed yield, minimizing capacity is equivalent to minimizing waste.
    result.crops=best.front();
    result.count=-best[stages-2];
    result.waste=-best.back()-result.crops;
    if(p.rules.min_cost) result.cost=-best[2];
    result.overlap=-best[1];
    return result;
}

Result optimize_packing(const Packing& p,bool verbose) {
    Result result;
    std::vector<std::string> objectives={"watered_crops","negative_count","negative_waste"};
    if(p.soil_limit) objectives[0]="effective_crops";
    if(p.rules.min_cost) objectives.insert(objectives.begin()+1,"negative_cost");
    const int stages=static_cast<int>(objectives.size());
    std::vector<int> best(stages);
    const int n=p.packing_rows();
    for(int s=0;s<stages;++s) {
        HighsLp lp=base_model(n);
        if(p.soil_limit) lp.row_upper_.back()=p.soil_limit;
        for(int j=0;j<s;++j) {
            lp.row_lower_.push_back(best[j]);
            lp.row_upper_.push_back(best[j]);
            ++lp.num_row_;
        }
        for(const auto& a:p.options) {
            for(int i:a.cells) entry(lp,i,1);
            if(a.soil()) entry(lp,n-1,1);
            for(int j=0;j<s;++j) entry(lp,n+j,a.score[j]);
            finish_column(lp,a.score[s]);
        }
        auto solution=solve(std::move(lp),verbose);
        result.chosen=std::move(solution.selected);
        for(int j=0;j<=s;++j) {
            int value=0;
            for(int i:result.chosen) value+=p.options.at(i).score[j];
            if(j<s && value!=best[j]) throw std::logic_error("objective lock failed");
            best[j]=value;
        }
        result.stages.push_back({{"objective",objectives[s]},{"value",best[s]},
            {"lp_upper_bound",solution.lp_bound},{"method",solution.mip?"MIP":"integral_LP"},
            {"solver_status","optimal"},{"dual",certificate(p,s,best,solution.dual)}});
        auto& record=result.stages.back();
        if(p.soil_limit && !record.at("dual").at("tight").get<bool>()) {
            int remaining=63;
            std::vector<Split> path;
            auto proof=split_proof(p,s,best,path,remaining);
            if(!proof.is_null()) record["split_proof"]=std::move(proof);
        }
    }
    result.crops=best.front();
    result.count=-best[stages-2];
    result.waste=-best.back();
    if(p.rules.min_cost) result.cost=-best[1];
    return result;
}
} // namespace

Result optimize(const Grid& grid,const Packing& p,bool verbose) {
    Result result=p.rules.yield_first ? optimize_union(grid,p,verbose) : optimize_packing(p,verbose);
    result.witnesses=find_witnesses(grid,p.rules.largest(),verbose);
    if(result.witnesses.size()+result.crops>grid.crops.size()+p.soil_limit)
        throw std::logic_error("invalid witness bound");
    align_layouts(grid,p,result,verbose);
    return result;
}
} // namespace ginger
