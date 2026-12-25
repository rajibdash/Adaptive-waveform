// Author: Rajib Dash
// OFDM timing calculations. Must match SystemConfig in
// src/adaptive_waveform/config.py.
#pragma once

namespace adaptive_waveform {

// Exact value by definition of the metre.
inline constexpr double kSpeedOfLightMps = 299'792'458.0;

// Radio settings that define the timing of one OFDM symbol. The calculations are
// constexpr, so they can also be used at compile time.
struct Numerology {
  double carrier_frequency_hz;
  double subcarrier_spacing_hz;
  int fft_size;
  int cp_length_samples;

  // An FFT of N points at spacing df covers N x df of bandwidth.
  constexpr double sample_rate_hz() const {
    return fft_size * subcarrier_spacing_hz;
  }

  // Longest path delay that does not cause overlap between symbols.
  constexpr double cp_duration_s() const {
    return cp_length_samples / sample_rate_hz();
  }

  // Maximum Doppler shift, f_D = v * f_c / c.
  constexpr double max_doppler_hz(double speed_mps) const {
    return speed_mps * carrier_frequency_hz / kSpeedOfLightMps;
  }
};

}  // namespace adaptive_waveform
