// Offline storm probe. Distances are kilometres relative to cruise altitude.
// The noise, vector math and spherical projection follow ../clouds.cpp.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <vector>
using std::abs;
using std::max;
using std::min;
constexpr float PI = 3.14159265359f;
struct V {
    float x, y, z;
    V(float a = 0, float b = 0, float c = 0) : x(a), y(b), z(c) {}
    V operator+(V a) const { return {x + a.x, y + a.y, z + a.z}; }
    V operator-(V a) const { return {x - a.x, y - a.y, z - a.z}; }
    V operator*(float f) const { return {x * f, y * f, z * f}; }
    float dot(V a) const { return x * a.x + y * a.y + z * a.z; }
    V unit() const { return *this * (1.f / sqrtf(dot(*this))); }
};
inline float unit(float f) {
    return max(0.f, min(1.f, f));
}
inline float sstep(float a, float b, float x) {
    x = unit((x - a) / (b - a));
    return x * x * (3 - 2 * x);
}
inline float smooth(float x) {
    return x * x * (3 - 2 * x);
}
inline float mix(float a, float b, float x) {
    return a + (b - a) * x;
}
inline V mix(V a, V b, float x) {
    return a + (b - a) * x;
}
inline unsigned shuffle(unsigned a) {
    a ^= a >> 16;
    a *= 0x7feb352d;
    a ^= a >> 15;
    a *= 0x846ca68b;
    a ^= a >> 16;
    return a;
}
inline float randf(unsigned a) {
    return (shuffle(a) >> 8) * (1.f / 16777216);
}
constexpr unsigned N = 128, mask = N - 1;
alignas(64) float noise[(N + 1) * (N + 1) * (N + 1)];
void setup() {
    float *p = noise;
    for (unsigned z = 0; z <= N; z++)
        for (unsigned y = 0; y <= N; y++)
            for (unsigned x = 0; x <= N; x++)
                *p++ = randf((x & mask) + N * ((y & mask) + N * (z & mask)) + 81361);
}
inline float bilerp(const float *p, float u, float v) {
    return mix(mix(p[0], p[1], u), mix(p[N + 1], p[N + 2], u), v);
}
inline float n2(float x, float y) {
    int a = floorf(x), b = floorf(y);
    int idx = (a & mask) + (N + 1) * (b & mask);
    return bilerp(noise + idx, smooth(x - a), smooth(y - b));
}
inline float n3(V v) {
    int a = floorf(v.x), b = floorf(v.y), c = floorf(v.z);
    const float *p = noise + (a & mask) + (N + 1) * ((b & mask) + (N + 1) * (c & mask));
    float x = smooth(v.x - a), y = smooth(v.y - b);
    return mix(bilerp(p, x, y), bilerp(p + (N + 1) * (N + 1), x, y), smooth(v.z - c));
}
inline V warp(V p) {
    return {1.8f * p.y + 1.013f * p.x, 1.8f * p.x - 1.013f * p.y, 2.073f * p.z};
}

// Sunward sweep below assumes +x, with |y/x| and z/x in [0, 1].
static const V sun = V(1, -.348, .174).unit();
struct Cell {
    float x, y, r, top;
};
constexpr Cell cores[] = {{8.7, -11.1, 3.55, 4.7}, {13, -13.1, 2.1, 1.3},  {16.8, -2.72, 3.75, 2.35},
                          {10.5, 1.6, 3.29, 4.8},  {15, 3.6, 2.9, 1.2},    {9.7, 14.35, 3.5, 4.3},
                          {2.3, -8.5, 2.8, .4},    {-14, -2.1, 4.8, 2.5},  {-13, -15, 3.7, -1.7},
                          {-18, 6.6, 4.6, 2.5},    {-9, 11.3, 2.6, .25},   {-7, 17, 5.2, 2.5},
                          {.7, 14, 4.4, -.4},      {-8.3, 1.0, 2.65, -1.6}};

// Sculpt the front at low resolution, then erode it at camera resolution.
// A positive value is a distance into the cloud, a negative value clear air.
float front(V p) {
    float z = p.z;
    V q = p * .421f + V(16.42, -.57, 10.22);
    float v = n3(q) - .5f, e = n3(warp(q)) - .5f;
    float f = n3(warp(warp(q))) - .5f;
    float turbulence = 2.32f * v + 1.38f * e + .82f * f;
    float a = n2(p.x * .174f + 7.13, p.y * .211f - .95) - .5f;
    float b = n2(p.y * .473f, p.x * .501f) - .5f;
    // Sheared scud beneath the observer and a separate high anvil ceiling.
    float base = -3.94f + 2.41f * a + 1.22f * b - z + .69f * turbulence;
    float wind = n2(p.y * .314f + .03f * p.x, p.x * .061f) - .5f;
    float scud = -2.61f + 1.28f * wind + 1.71f * a - z + .46f * turbulence;
    base = max(base, min(scud, .13f + 2.05f * wind + b - .6f * a + .28f * turbulence));
    float flat = 3.29f + .12f * p.z - .21f * p.x + .06f * p.y;
    float cap = min(z - 3.85f + .98f * a, 5.58f - z + .35f * b) + turbulence * .37f;
    base = max(base, min(cap, flat - 3.2f + .52f * turbulence));
    // Stronger winds aloft spread and tilt the upper parts of the cores.
    float lift = sstep(2.1f, 4.55f, z);
    float x = p.x + .22f * z + 2.53f * lift + v * 1.13f;
    float y = p.y + .15f * z - .87f * lift + e * .91f;
    float wall = -99;
    for (auto c : cores) {
        float shape = c.r + lift * 2.7f - .61f * sstep(-2.2f, -1.2f, z) + .51f * sstep(.12f, 2.6f, z);
        float dx = (x - c.x), dy = (y - c.y);
        float side = (shape * shape - dx * dx - dy * dy) * (.54f / shape);
        float roof = c.top - z;
        float corner = unit(1.0f - abs(side - roof) * .54f);
        wall = max(wall, min(side, roof) - .46f * corner * corner);
    }
    wall += turbulence * 1.38f;
    // Arcus and fragments ahead of the rain core.
    float shelf = .73f - abs(z + 1.72f + 1.02f * a + .33f * e) + .26f * turbulence;
    wall = max(wall, min(shelf, wall + 1.33f + .83f * b));
    // A torn veil of stratiform cloud behind the cells rides in a
    // stronger wind and breaks the apparent horizon over the rain run.
    float ridge = n2(p.y * .073f + 15.2, p.x * .096f) - .5f;
    float altitude = .78f + ridge * 4.f - .73f * v + 1.18f * a;
    float outflow = .299f + 1.93f * ridge - abs(z - altitude) + turbulence * .42f;
    float ring = sstep(17.f, 21.f, sqrtf(p.x * p.x + p.y * p.y));
    return max(max(wall, base), outflow - 4.f * (1 - ring));
}
constexpr int nx = 384, ny = 384, nz = 80;
constexpr float res = 6.f;
std::vector<float> shape(nx * ny * nz), sunlight(nx * ny * nz);
inline int index3(int i, int j, int k) {
    return (k * ny + j) * nx + i;
}
inline V position(int i, int j, int k) {
    return V(i - nx / 2, j - ny / 2, k - nz / 2) * (1.f / res);
}
inline float sample(const float *field, V p, float outside = -4.f) {
    p = p * res + V(nx / 2, ny / 2, nz / 2);
    int i = floorf(p.x), j = floorf(p.y), k = floorf(p.z);
    if (i < 0 || j < 0 || k < 0 || i >= nx - 1 || j >= ny - 1 || k >= nz - 1)
        return outside;
    float u = p.x - i, v = p.y - j, w = p.z - k;
    auto plane = [&](const float *t) { return mix(mix(t[0], t[1], u), mix(t[nx], t[nx + 1], u), v); };
    const float *t = field + index3(i, j, k);
    return mix(plane(t), plane(t + nx * ny), w);
}

inline float detail(V p, int octaves) {
    float gust = sstep(-.82f, -2.38f, p.z);
    V t = V(3.21f * p.x + (p.z + .82f) * 1.61f * gust, p.y * 3.64f, 4.08f * p.z + 1.16f * gust * p.z) +
          V(23.61f, -.21f, -3.93f);
    float f = .0f, gain = .70f - .136f * gust;
    for (int i = 0; i < octaves; i++) {
        float v = n3(t) - .5f;
        f += gain * (v - .67f * (v * v - .052f));
        gain *= .545f;
        t = warp(t) + V(.154f, -.291f, .714f);
    }
    return f;
}
inline float rho(float d) {
    return unit(d * 2.92f);
}
// Sweep the volume upwind once. The bilinear footprint expands with
// shadow distance, from sharp local scallops to broad distant shadows.
void illuminate() {
    float u = -sun.y / sun.x, v = sun.z / sun.x;
    for (int k = nz - 1; k >= 0; k--)
        for (int j = 0; j < ny; j++)
            for (int i = nx - 1; i >= 0; i--) {
                int idx = index3(i, j, k);
                float beam = 1;
                if (i < nx - 1 && j > 0 && k < nz - 1) {
                    auto a = &sunlight[idx + 1];
                    auto b = a + nx * ny;
                    beam = mix(mix(a[0], a[-nx], u), mix(b[0], b[-nx], u), v);
                }
                float opacity = unit(.33f + shape[idx] * 1.86f);
                sunlight[idx] = beam * expf(-4.82f * opacity / (res * sun.x));
            }
}

float lightReach(V p) {
    // Resolve the fine volume over the first 760 m, then use the cache.
    float depth = 0, step = .054f, r = .031f;
    for (int j = 0; j < 5; j++) {
        V t = p + sun * r;
        float z = sample(shape.data(), t);
        if (z > -.52f && z < .85f)
            z += detail(t, 3);
        depth += rho(z) * step;
        r += 1.3f * step;
        step *= 1.53f;
    }
    return expf(-6.48f * depth) * sample(sunlight.data(), p + sun * .76f, 1);
}

float wisps(V d) {
    float u = atan2f(d.y, d.x);
    V p(.49f * d.x - 2.f, .66f * d.y + 3.f, d.z * 5.f);
    float f = 0, gain = 1;
    p.z += .041f * sinf(u * 7) + .062f * cosf(u * 5);
    for (int k = 0; k < 8; k++) {
        f += gain * (n3(p) - .5f);
        p = warp(p) + V(.274f, .714f, 3.13f);
        gain *= .61f;
    }
    return f;
}

V background(V d, float cosSun) {
    float h = max(0.f, d.z);
    V sky = mix(V(.309, .401, .52), V(.021, .057, .131), 1 - expf(-6.6f * h));
    float glow = powf(max(0.f, cosSun), 3);
    float band = expf(-abs(d.z + .022f) * 21);
    sky = sky + V(.91, .594, .35) * (glow * band + .24f * glow);
    sky = sky + V(.207, .191, .161) * band;
    float veil = sstep(-.034f, .32f, wisps(d)) * (1 - sstep(.0f, .26f, abs(d.z)));
    return mix(sky, V(.082, .126, .184) + V(.125, .121, .113) * glow, veil * .78f);
}

V march(V d, float jitter) {
    float dot = d.dot(sun);
    V sky = background(d, dot);
    float phase = .049f + .132f * max(dot, 0.f) + .057f / powf(1.48f - 1.418f * dot, 1.49f);
    float haze = .023f;
    V curtain = V(.059, .097, .164) + sky * .047f;
    V shafts = V(.44, .398, .373) * (.21f + phase * .99f);
    float eye = .88f, tr = 1;
    float stop = min(31.f, 6.42f / max(.001f, abs(d.z)));
    V light(0, 0, 0);
    while (eye < stop && tr > .003f) {
        V p = d * eye;
        float dist = sample(shape.data(), p);
        float step = .015f + .00165f * eye;
        if (dist < -.74f)
            step = min(.49f, max(step, (-dist - .61f) * .24f));
        // Integrate light shafts even where the ray is clear of droplets.
        float mist = step * haze;
        float beam = sample(sunlight.data(), p, 1.f);
        light = light + (curtain + shafts * beam) * (mist * tr);
        tr *= 1 - mist;
        if (dist < -.74f) {
            eye += step;
            continue;
        }
        float dt = step * (jitter - .5f);
        p = p + d * dt;
        float a = sample(shape.data(), p) + detail(p, 6);
        if (a > 0) {
            float dense = rho(a);
            float alpha = 1 - expf(-step * 6.31f * dense);
            float reach = lightReach(p);
            // Three upward cones estimate local skylight occlusion.
            float occ = 0;
            for (V dir : {V(.48f, -.5f, .77f), V(.35f, .83f, .4f), V(-.72f, .4f, .55f)}) {
                for (float radius : {.098f, .25f, .53f, 1.12f}) {
                    V t = p + dir * radius;
                    float zz = sample(shape.data(), t);
                    if (zz > -.5 && zz < .6)
                        zz += detail(t, 3);
                    occ += rho(zz + .1f);
                }
            }
            float ao = expf(-.323f * occ);
            float powder = .58f + .42f * dense;
            float bounce = .159f * sqrtf(reach) + .089f * sqrtf(beam);
            V cloud = V(.009, .016, .034) + V(.148, .196, .269) * ((.036f + 1.51f * ao) * powder) +
                      V(1, .887, .80) * ((reach * phase + bounce) * powder * .95f);
            light = light + cloud * (tr * alpha);
            tr *= 1 - alpha;
        }
        eye += step;
    }
    return light + sky * tr;
}

// March the same volume without a fixed light. Save the optical centre of
// the visible droplets, their exposure to nearby light and their density.
// A flash can then move between the cells in the viewer. Distance is in
// 26 km units. A clear ray contributes only a far depth.
V cells(V d, float jitter) {
    float eye = .88f, tr = 1;
    float stop = min(31.f, 6.42f / max(.001f, abs(d.z)));
    V shell;
    while (eye < stop && tr > .003f) {
        V p = d * eye;
        float dist = sample(shape.data(), p);
        float step = .015f + .00165f * eye;
        if (dist < -.74f) {
            eye += min(.49f, max(step, (-dist - .61f) * .24f));
            continue;
        }
        p = p + d * (step * (jitter - .5f));
        float a = sample(shape.data(), p) + detail(p, 6);
        if (a > 0) {
            float dense = rho(a);
            float alpha = 1 - expf(-step * 6.31f * dense);
            float blocked = 0;
            for (V axis : {V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)}) {
                for (float r : {-.39f, -.125f, .125f, .39f}) {
                    V q = p + axis * r;
                    float z = sample(shape.data(), q);
                    if (z > -.5f && z < .6f)
                        z += detail(q, 4);
                    blocked += rho(z);
                }
            }
            shell = shell + V(unit(eye / 26.f), 1 - blocked / 12, dense) * (tr * alpha);
            tr *= 1 - alpha;
        }
        eye += step;
    }
    shell.x += tr;
    return shell;
}

template <class T> void parallel(int threads, int rows, T task) {
    std::atomic<int> row = 0;
    auto work = [&]() {
        while (true) {
            int y = row.fetch_add(1);
            if (y >= rows)
                break;
            task(y);
        }
    };
    std::vector<std::thread> pool;
    for (int i = 0; i < threads - 1; i++)
        pool.emplace_back(work);
    work();
    for (auto &t : pool)
        t.join();
}
int main(int argc, char **argv) {
    bool depth = argc == 6 && strcmp(argv[5], "--cells") == 0;
    if (!depth && argc != 5)
        return 1;
    int w = atoi(argv[1]), h = w / 2, samples = atoi(argv[2]), threads = atoi(argv[3]);
    if (w < 16 || w > 8192 || w % 2 || samples < 1 || samples > 64 || threads < 1 || threads > 5)
        return 1;
    setup();
    auto start = std::chrono::steady_clock::now();
    parallel(threads, nz, [&](int k) {
        for (int j = 0; j < ny; j++)
            for (int i = 0; i < nx; i++)
                shape[index3(i, j, k)] = front(position(i, j, k));
    });
    if (!depth)
        illuminate();
    static_assert(sizeof(V) == 12, "Expect three packed float channels");
    std::vector<V> out(size_t(w) * h);
    parallel(threads, h, [&](int y) {
        if (y % max(1, h / 10) == 0) {
            double tm = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
            fprintf(stderr, "Storm %d / %d  %.2f s\n", y, h, tm);
        }
        for (int x = 0; x < w; x++) {
            V a;
            for (int s = 0; s < samples; s++) {
                unsigned idx = unsigned(y * w + x) * samples + s;
                float ox = (float(s) + randf(idx + 42)) / samples;
                float oy = fmodf(s * .618033988f + randf(y * w + x + 342), 1);
                // Inverse of cloudSphere in viewer/skyway/flight/sky.glsl.
                float u = (.5f - (x + ox) / w) * 2 * PI, v = (.5f - (y + oy) / h) * PI;
                V d(cosf(u) * cosf(v), sinf(u) * cosf(v), sinf(v));
                float shift = fmodf(s * .41421356f + randf(y * w + x + 50044), 1);
                a = a + (depth ? cells(d, shift) : march(d, shift));
            }
            out[size_t(y) * w + x] = a * (1.f / samples);
        }
    });
    FILE *f = fopen(argv[4], "wb");
    if (!f)
        return 2;
    bool ok = fwrite(out.data(), sizeof(V), out.size(), f) == out.size();
    return fclose(f) != 0 || !ok;
}
