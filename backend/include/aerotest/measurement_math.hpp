#pragma once
#include <Eigen/Core>

namespace aerotest {
// Components must share units. Matrix is a dimensionless engineering mapping,
// not necessarily a rotation. Reject nonfinite inputs and arithmetic overflow.
Eigen::Vector3d map_vector(const Eigen::Matrix3d& matrix, const Eigen::Vector3d& value);
double vector_magnitude(const Eigen::Vector3d& value);
double vector_dot(const Eigen::Vector3d& left, const Eigen::Vector3d& right);
Eigen::Vector3d vector_cross(const Eigen::Vector3d& left, const Eigen::Vector3d& right);
}  // namespace aerotest
