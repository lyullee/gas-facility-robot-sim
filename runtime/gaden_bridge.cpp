#include <gaden/RunningSimulation.hpp>
#include <numbers>

using gaden::Environment;
using gaden::Vector3;
namespace vmath = gaden::vmath;

static void* make_gaden_impl(float source_x, float source_y, float source_z, float grams_per_hour,
                 float wind_x, float wind_y, const float* boxes, int count,
                 const float* cylinders, int cylinder_count, const float* bounds,
                 const unsigned char* occupancy = nullptr) {
    try {
        auto world = std::make_shared<gaden::EnvironmentConfiguration>();
        auto& env = world->environment;
        const Vector3 low{bounds[0], bounds[1], bounds[2]};
        const Vector3 high{bounds[3], bounds[4], bounds[5]};
        const float cell_size = bounds[6];
        const auto span = (high - low) / cell_size;
        env.description = {{int(std::lround(span.x)), int(std::lround(span.y)), int(std::lround(span.z))},
                           low, high, cell_size};
        env.cells.resize(env.numCells(), Environment::CellState::Free);
        for (size_t i = 0; i < env.numCells(); ++i) {
            const auto cell = env.indicesFrom1D(i);
            const auto center = env.coordsOfCellCenter(cell);
            const auto dimensions = env.description.dimensions;
            if (cell.x == 0 || cell.x == dimensions.x-1 || cell.y == 0 ||
                cell.y == dimensions.y-1 || cell.z == dimensions.z-1) {
                env.cells[i] = Environment::CellState::Outlet;
                continue;
            }
            if (occupancy) {
                if (occupancy[i]) env.cells[i] = Environment::CellState::Obstacle;
                continue;
            }
            for (int j = 0; j < count; ++j) {
                const auto* b = boxes + j * 6;
                const float half_cell = env.description.cellSize / 2;
                if (center.x + half_cell > b[0] && center.x - half_cell < b[1] &&
                    center.y + half_cell > b[2] && center.y - half_cell < b[3] &&
                    center.z + half_cell > b[4] && center.z - half_cell < b[5]) {
                    env.cells[i] = Environment::CellState::Obstacle;
                    break;
                }
            }
            if (env.cells[i] != Environment::CellState::Free) continue;
            for (int j = 0; j < cylinder_count; ++j) {
                const auto* c = cylinders + 7 * j;
                const Vector3 start{c[0], c[1], c[2]}, end{c[3], c[4], c[5]};
                const auto axis = end - start;
                const auto fraction = vmath::dot(center - start, axis) / vmath::sqrlength(axis);
                if (fraction >= 0 && fraction <= 1 &&
                    vmath::sqrlength(center - (start + axis * fraction)) <= c[6] * c[6]) {
                    env.cells[i] = Environment::CellState::Obstacle;
                    break;
                }
            }
        }
        std::vector<Vector3> wind(env.numCells(), {wind_x, wind_y, 0});
        world->windSequence.Initialize(std::vector<std::vector<Vector3>>{std::move(wind)}, env.numCells(), {});
        gaden::RunningSimulation::Parameters params;
        params.source->sourcePosition = {source_x, source_y, source_z};
        params.source->gasType = gaden::GasType::methane;
        params.filamentInitialSigma = 25;
        params.filamentGrowthGamma = 30;
        params.filamentNoise_std = 0;
        constexpr double filaments_per_second = 20;
        constexpr double methane_grams_per_mole = 16.043;
        const double moles_per_filament = grams_per_hour / (3600 * methane_grams_per_mole * filaments_per_second);
        const double gaussian_volume_cm3 = std::pow(2 * std::numbers::pi, 1.5) *
            std::pow(params.filamentInitialSigma, 3);
        const double air_moles_cm3 = params.pressure / (gaden::R * params.temperature);
        params.filamentPPMcenter_initial = 1e6 * moles_per_filament / (gaussian_volume_cm3 * air_moles_cm3);
        params.numFilaments_sec = grams_per_hour > 0 ? filaments_per_second : 0;
        return new gaden::RunningSimulation(params, world);
    } catch (const std::exception& error) {
        fprintf(stderr, "GADEN initialization failed: %s\n", error.what());
        return nullptr;
    }
}

extern "C" {
void* make_gaden(float source_x, float source_y, float source_z, float grams_per_hour,
                 float wind_x, float wind_y, const float* boxes, int count,
                 const float* cylinders, int cylinder_count, const float* bounds) {
    return make_gaden_impl(source_x, source_y, source_z, grams_per_hour,
                           wind_x, wind_y, boxes, count, cylinders, cylinder_count, bounds);
}

void* make_gaden_grid(float source_x, float source_y, float source_z, float grams_per_hour,
                     float wind_x, float wind_y, const unsigned char* occupancy, const float* bounds) {
    return make_gaden_impl(source_x, source_y, source_z, grams_per_hour,
                           wind_x, wind_y, nullptr, 0, nullptr, 0, bounds, occupancy);
}

void advance_gaden(void* handle, int steps) {
    auto& sim = *static_cast<gaden::RunningSimulation*>(handle);
    for (int i = 0; i < steps; ++i) sim.AdvanceTimestep();
}

float sample_gaden(void* handle, float x, float y, float z) {
    return static_cast<gaden::RunningSimulation*>(handle)->SampleConcentration({x, y, z});
}

void close_gaden(void* handle) {
    delete static_cast<gaden::RunningSimulation*>(handle);
}
}
