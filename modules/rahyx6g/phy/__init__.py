"""Physical-layer models for RAHYX-6G (software models; see docs/RAHYX6G_WIRELESS.md).

thz       free-space + molecular-absorption path loss, link budget, noise, SNR, capacity
antenna   ULA/UPA steering vectors, array factor, beamwidth, beamforming, DFT codebooks
channel   shadowing, Rayleigh/Rician fading with Doppler (Jakes/Gauss-Markov), BER/PER, SINR
ris       RIS cascaded channel, closed-form co-phasing and quantised phase optimisation
mobility  random-waypoint mobility, beam tracking, A3-style handover
fec       Reed-Solomon RS(n, k) over GF(2^8) (Berlekamp-Massey / Chien / Forney)
"""
