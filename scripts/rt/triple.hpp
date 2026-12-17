// The surface grid is also built on Linux without an Apple SIMD SDK.
#pragma once
#include <algorithm>
#include <cmath>

template<class T> struct Triple {
    T x,y,z;
    T& operator[](int i){return i==0?x:i==1?y:z;}
    T operator[](int i)const{return i==0?x:i==1?y:z;}
    Triple operator-(Triple b)const{return {x-b.x,y-b.y,z-b.z};}
    Triple operator+(Triple b)const{return {x+b.x,y+b.y,z+b.z};}
    Triple operator*(T k)const{return {x*k,y*k,z*k};}
    Triple operator/(T k)const{return {x/k,y/k,z/k};}
    Triple operator-(T k)const{return {x-k,y-k,z-k};}
    Triple operator+(T k)const{return {x+k,y+k,z+k};}
};
using V=Triple<float>;
using I=Triple<int>;
inline I integers(V a){return I{int(a.x),int(a.y),int(a.z)};}
inline bool outside(I a,I b){return a.x<0||a.y<0||a.z<0||a.x>=b.x||a.y>=b.y||a.z>=b.z;}
inline V low(V a,V b){return {std::min(a.x,b.x),std::min(a.y,b.y),std::min(a.z,b.z)};}
inline V high(V a,V b){return {std::max(a.x,b.x),std::max(a.y,b.y),std::max(a.z,b.z)};}
inline V clampUnit(V v){return low(V{1,1,1},high(V{-1,-1,-1},v));}
inline V crossProduct(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float lengthSquared(V a){return a.x*a.x+a.y*a.y+a.z*a.z;}
inline float maxComponent(V a){return std::max({std::abs(a.x),std::abs(a.y),std::abs(a.z)});}
inline V normalized(V a){return a/std::sqrt(lengthSquared(a));}
