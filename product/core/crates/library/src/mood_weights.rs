// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Placeholder.
pub struct Weights { pub bias: [f64; 5], pub audio: [[f64; 9]; 5], pub genre: [[f64; 12]; 5], pub words: [[f64; 8]; 5], pub second: f64 }
pub const WITH_EMBEDDING: Weights = Weights { bias: [0.2; 5], audio: [[0.0; 9]; 5], genre: [[0.0; 12]; 5], words: [[0.0; 8]; 5], second: 0.9 };
pub const PLAIN: Weights = Weights { bias: [0.2; 5], audio: [[0.0; 9]; 5], genre: [[0.0; 12]; 5], words: [[0.0; 8]; 5], second: 0.9 };
pub const WORDS_MEAN: [f64; 8] = [0.0; 8];
pub static EMBEDDING: [[f32; 512]; 5] = [[0.0; 512]; 5];
