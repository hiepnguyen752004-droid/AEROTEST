#include "../include/aerotest/measurement_math.hpp"
#include <Eigen/Geometry>
#include <cmath>
#include <stdexcept>

namespace aerotest {
namespace {
void finite(const Eigen::Vector3d& value) {
    if (!value.allFinite()) throw std::invalid_argument("Vector must be finite");
}
double checked(double value) {
    if (!std::isfinite(value)) throw std::overflow_error("Nonfinite math result");
    return value;
}
Eigen::Vector3d checked(Eigen::Vector3d value) {
    if (!value.allFinite()) throw std::overflow_error("Nonfinite vector result");
    return value;
}
}
Eigen::Vector3d map_vector(const Eigen::Matrix3d& matrix, const Eigen::Vector3d& value) {
    finite(value);
    if (!matrix.allFinite()) throw std::invalid_argument("Matrix must be finite");
    return checked(Eigen::Vector3d(matrix * value));
}
double vector_magnitude(const Eigen::Vector3d& value) {
    finite(value);
    return checked(value.stableNorm());
}
double vector_dot(const Eigen::Vector3d& left, const Eigen::Vector3d& right) {
    finite(left); finite(right);
    return checked(left.dot(right));
}
Eigen::Vector3d vector_cross(const Eigen::Vector3d& left, const Eigen::Vector3d& right) {
    finite(left); finite(right);
    return checked(Eigen::Vector3d(left.cross(right)));
}
}  // namespace aerotest
