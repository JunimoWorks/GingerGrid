#pragma once
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>

namespace ginger {
using Scaled = std::int64_t;
inline Scaled plus_product(Scaled a,Scaled b,int factor) {
    constexpr Scaled limit=std::numeric_limits<Scaled>::max();
    if(b==std::numeric_limits<Scaled>::min() ||
       (factor && std::abs(b)>limit/std::abs(Scaled(factor))))
        throw std::overflow_error("certificate product overflow");
    const Scaled v=b*factor;
    if((v>0 && a>limit-v) || (v<0 && a< -limit-v))
        throw std::overflow_error("certificate sum overflow");
    return a+v;
}
} // namespace ginger
