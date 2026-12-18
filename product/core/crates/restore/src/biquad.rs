// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! RBJ cookbook biquad (transposed direct form II), any sample rate.

#[derive(Clone, Copy, Debug)]
pub enum Kind {
    Hp,
    Lp,
    Bp,
    LowShelf,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Biquad {
    b: [f32; 3],
    a: [f32; 2],
    z: [f32; 2],
}

impl Biquad {
    pub fn new(kind: Kind, rate: f32, f: f32, q: f32, gain_db: f32) -> Self {
        let mut b = Self::default();
        b.set(kind, rate, f, q, gain_db);
        b
    }

    /// New coefficients, state kept (for slowly moving filters).
    pub fn set(&mut self, kind: Kind, rate: f32, f: f32, q: f32, gain_db: f32) {
        let w = std::f32::consts::TAU * f.min(0.45 * rate) / rate;
        let (sn, cs) = w.sin_cos();
        let al = sn / (2.0 * q);
        let a = 10f32.powf(gain_db / 40.0);
        let sq = 2.0 * a.sqrt() * al;
        let (b0, b1, b2, a0, a1, a2) = match kind {
            Kind::Hp => ((1.0 + cs) / 2.0, -(1.0 + cs), (1.0 + cs) / 2.0, 1.0 + al, -2.0 * cs, 1.0 - al),
            Kind::Lp => ((1.0 - cs) / 2.0, 1.0 - cs, (1.0 - cs) / 2.0, 1.0 + al, -2.0 * cs, 1.0 - al),
            Kind::Bp => (al, 0.0, -al, 1.0 + al, -2.0 * cs, 1.0 - al),
            Kind::LowShelf => (
                a * ((a + 1.0) - (a - 1.0) * cs + sq),
                2.0 * a * ((a - 1.0) - (a + 1.0) * cs),
                a * ((a + 1.0) - (a - 1.0) * cs - sq),
                (a + 1.0) + (a - 1.0) * cs + sq,
                -2.0 * ((a - 1.0) + (a + 1.0) * cs),
                (a + 1.0) + (a - 1.0) * cs - sq,
            ),
        };
        self.b = [b0 / a0, b1 / a0, b2 / a0];
        self.a = [a1 / a0, a2 / a0];
    }

    #[inline]
    pub fn run(&mut self, x: f32) -> f32 {
        let y = self.b[0] * x + self.z[0];
        self.z[0] = crate::flush(self.b[1] * x - self.a[0] * y + self.z[1]);
        self.z[1] = crate::flush(self.b[2] * x - self.a[1] * y);
        y
    }
}
