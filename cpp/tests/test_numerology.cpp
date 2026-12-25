// Author: Rajib Dash
// Checks the C++ calculations against tests/reference/numerology.csv,
// which the Python tests also read.
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "adaptive_waveform/numerology.hpp"

namespace {

// Relative comparison, because the values range from microseconds to gigahertz.
// The lower bound allows an expected value of zero.
bool close(double actual, double expected) {
  return std::abs(actual - expected) <= 1e-9 * std::max(1e-12, std::abs(expected));
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cerr << "usage: test_numerology <reference.csv>\n";
    return 2;
  }
  // A changed column order would compare the wrong values, so the header must match exactly.
  std::ifstream file(argv[1]);
  std::string line;
  if (!std::getline(file, line) ||
      line != "carrier_frequency_hz,subcarrier_spacing_hz,fft_size,cp_length_samples,"
              "speed_mps,sample_rate_hz,cp_duration_s,max_doppler_hz") {
    std::cerr << "missing file or unexpected header: " << argv[1] << '\n';
    return 1;
  }

  int rows = 0;
  int failures = 0;
  while (std::getline(file, line)) {
    // One row: five settings, then three expected results calculated independently.
    std::vector<double> v;
    std::stringstream cells(line);
    for (std::string cell; std::getline(cells, cell, ',');) v.push_back(std::stod(cell));
    if (v.size() != 8) {
      std::cerr << "bad row: " << line << '\n';
      return 1;
    }
    const adaptive_waveform::Numerology n{v[0], v[1], static_cast<int>(v[2]),
                                          static_cast<int>(v[3])};
    ++rows;
    if (!close(n.sample_rate_hz(), v[5]) || !close(n.cp_duration_s(), v[6]) ||
        !close(n.max_doppler_hz(v[4]), v[7])) {
      std::cerr << "mismatch: " << line << '\n';
      ++failures;
    }
  }
  std::cout << rows << " rows, " << failures << " failures\n";
  // An empty file must not count as a success.
  return rows > 0 && failures == 0 ? 0 : 1;
}
