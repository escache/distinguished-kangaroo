use crypto_bigint::{impl_modulus, modular::constant_mod::Residue, U256};
use pyo3::{exceptions::PyValueError, prelude::*};

const P: U256 =
    U256::from_be_hex("FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F");
const N: U256 =
    U256::from_be_hex("FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141");

impl_modulus!(
    FieldModulus,
    U256,
    "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F"
);

type F = Residue<FieldModulus, 4>;
type PointWords = (u64, u64, u64, u64, u64, u64, u64, u64);
type XWords = (u64, u64, u64, u64);
type DistanceWords = (u64, u64, u64, u64);

#[derive(Clone, Copy, Debug, PartialEq)]
struct Point {
    x: F,
    y: F,
}

fn field(value: U256) -> F {
    F::new(&value)
}

fn field_u64(value: u64) -> F {
    field(U256::from_u64(value))
}

fn point_from_tuple(value: PointWords) -> Point {
    let (x3, x2, x1, x0, y3, y2, y1, y0) = value;
    Point {
        x: field(U256::from_words([x0, x1, x2, x3])),
        y: field(U256::from_words([y0, y1, y2, y3])),
    }
}

fn point_to_tuple(point: Point) -> PointWords {
    let x = point.x.retrieve().to_words();
    let y = point.y.retrieve().to_words();
    (x[3], x[2], x[1], x[0], y[3], y[2], y[1], y[0])
}

fn x_to_words(value: U256) -> XWords {
    let words = value.to_words();
    (words[3], words[2], words[1], words[0])
}

fn distance_from_words(value: DistanceWords) -> U256 {
    U256::from_words([value.3, value.2, value.1, value.0])
}

fn distance_to_words(value: U256) -> DistanceWords {
    let words = value.to_words();
    (words[3], words[2], words[1], words[0])
}

fn finish_add(a: Point, b: Point, numerator: F, inverse: F) -> Point {
    let slope = numerator * inverse;
    let x3 = slope * slope - a.x - b.x;
    let y3 = slope * (a.x - x3) - a.y;
    Point { x: x3, y: y3 }
}

fn affine_add(a: Point, b: Point) -> Option<Point> {
    let zero = F::ZERO;
    if a.x == b.x {
        if a.y + b.y == zero {
            return None;
        }
        let denominator = a.y + a.y;
        let (inverse, invertible) = denominator.invert();
        assert!(bool::from(invertible), "doubling denominator was zero");
        let numerator = field_u64(3) * a.x * a.x;
        return Some(finish_add(a, a, numerator, inverse));
    }
    let denominator = b.x - a.x;
    let (inverse, invertible) = denominator.invert();
    assert!(bool::from(invertible), "addition denominator was zero");
    let numerator = b.y - a.y;
    Some(finish_add(a, b, numerator, inverse))
}

fn batch_add(points: &[Option<Point>], jumps: &[Point], indices: &[usize]) -> Vec<Option<Point>> {
    let zero = F::ZERO;
    let mut out = vec![None; points.len()];
    let mut denominators = Vec::with_capacity(indices.len());
    let mut numerators = Vec::with_capacity(indices.len());
    let mut pairs = Vec::with_capacity(indices.len());

    for &index in indices {
        let Some(a) = points[index] else { continue };
        let b = jumps[index];
        if a.x == b.x {
            if a.y + b.y == zero {
                out[index] = None;
                continue;
            }
            let denominator = a.y + a.y;
            if denominator == zero {
                out[index] = None;
                continue;
            }
            denominators.push(denominator);
            numerators.push(field_u64(3) * a.x * a.x);
            pairs.push((index, a, a));
        } else {
            denominators.push(b.x - a.x);
            numerators.push(b.y - a.y);
            pairs.push((index, a, b));
        }
    }
    if denominators.is_empty() {
        return out;
    }

    let mut prefix = Vec::with_capacity(denominators.len());
    let mut product = F::ONE;
    for denominator in &denominators {
        product *= *denominator;
        prefix.push(product);
    }
    let (mut inverse, invertible) = product.invert();
    assert!(bool::from(invertible), "batch denominator product was zero");
    for i in (0..denominators.len()).rev() {
        let before = if i == 0 { F::ONE } else { prefix[i - 1] };
        let inverse_i = inverse * before;
        inverse *= denominators[i];
        let (index, a, b) = pairs[i];
        out[index] = Some(finish_add(a, b, numerators[i], inverse_i));
    }
    out
}

#[pyclass]
struct KangarooHerd {
    points: Vec<Option<Point>>,
    distances: Vec<U256>,
    jumps: Vec<U256>,
    jump_points: Vec<Point>,
    dp_bits: u8,
    herd_tag: u8,
    use_negation: bool,
}

#[pymethods]
impl KangarooHerd {
    #[new]
    #[pyo3(signature = (points, distances, jumps, jump_points, dp_bits, herd_tag, use_negation=true))]
    fn new(
        points: Vec<Option<PointWords>>,
        distances: Vec<DistanceWords>,
        jumps: Vec<u128>,
        jump_points: Vec<PointWords>,
        dp_bits: u8,
        herd_tag: u8,
        use_negation: bool,
    ) -> PyResult<Self> {
        if points.len() != distances.len() {
            return Err(PyValueError::new_err(
                "points and distances length mismatch",
            ));
        }
        if jumps.len() != jump_points.len() || jumps.is_empty() {
            return Err(PyValueError::new_err("invalid jump table"));
        }
        if dp_bits > 32 {
            return Err(PyValueError::new_err("dp_bits must be <= 32"));
        }
        Ok(Self {
            points: points
                .into_iter()
                .map(|point| point.map(point_from_tuple))
                .collect(),
            distances: distances.into_iter().map(distance_from_words).collect(),
            jumps: jumps.into_iter().map(U256::from_u128).collect(),
            jump_points: jump_points.into_iter().map(point_from_tuple).collect(),
            dp_bits,
            herd_tag,
            use_negation,
        })
    }

    fn step(&mut self) -> Vec<(XWords, DistanceWords, u8)> {
        let mut hits = Vec::new();
        for (index, point) in self.points.iter().enumerate() {
            let Some(point) = point else { continue };
            let raw_words = point.x.retrieve().to_words();
            let distinguished = self.dp_bits == 0
                || (self.dp_bits <= 64 && (raw_words[3] >> (64 - self.dp_bits as u32)) == 0);
            if distinguished {
                let x = U256::from_words(raw_words);
                let key = if self.use_negation {
                    let neg = P.wrapping_sub(&x);
                    if neg < x {
                        neg
                    } else {
                        x
                    }
                } else {
                    x
                };
                hits.push((
                    x_to_words(key),
                    distance_to_words(self.distances[index]),
                    self.herd_tag,
                ));
            }
        }

        let mask = self.jumps.len() - 1;
        let mut indices = Vec::with_capacity(self.points.len());
        let mut lane_jumps = vec![self.jump_points[0]; self.points.len()];
        for (index, point) in self.points.iter().enumerate() {
            if let Some(point) = point {
                let x = point.x.retrieve().to_words();
                let jump_index = (x[0] as usize) & mask;
                self.distances[index] = self.distances[index].add_mod(&self.jumps[jump_index], &N);
                lane_jumps[index] = self.jump_points[jump_index];
                indices.push(index);
            }
        }
        let updated = batch_add(&self.points, &lane_jumps, &indices);
        self.points = updated;
        hits
    }

    fn active(&self) -> usize {
        self.points.iter().filter(|point| point.is_some()).count()
    }

    fn points(&self) -> Vec<Option<PointWords>> {
        self.points
            .iter()
            .map(|point| point.map(point_to_tuple))
            .collect()
    }
}

#[pyfunction]
#[pyo3(signature = (a=None, b=None))]
fn point_add(a: Option<PointWords>, b: Option<PointWords>) -> Option<PointWords> {
    let a = a.map(point_from_tuple);
    let b = b.map(point_from_tuple);
    match (a, b) {
        (None, point) | (point, None) => point.map(point_to_tuple),
        (Some(a), Some(b)) => affine_add(a, b).map(point_to_tuple),
    }
}

#[pymodule]
fn kangaroo_fast(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<KangarooHerd>()?;
    m.add_function(wrap_pyfunction!(point_add, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    const G: PointWords = (
        0x79BE667EF9DCBBAC,
        0x55A06295CE870B,
        0x07029BFCDB2DCE28,
        0xD959F2815B16F817,
        0x483ADA7726A3C465,
        0x5DA4FBFC0E1108A8,
        0x8FD17B448A685541,
        0x99C47D08FFB10D4B,
    );
    const NEG_G: PointWords = (
        0x79BE667EF9DCBBAC,
        0x55A06295CE870B,
        0x07029BFCDB2DCE28,
        0xD959F2815B16F817,
        0xB7C52588D95C3B9A,
        0xA25B0403F1EEF757,
        0x702E84BB7597AABE,
        0x663B82F6004EEEE4,
    );
    #[test]
    fn batch_matches_scalar_for_mixed_lanes() {
        let g = point_from_tuple(G);
        let neg_g = point_from_tuple(NEG_G);
        assert_eq!(neg_g.x, g.x);
        assert_eq!(neg_g.y + g.y, F::ZERO);
        let points = vec![Some(g), Some(g), Some(neg_g), None];
        let jumps = vec![g; points.len()];
        let indices = vec![0, 1, 2];
        let actual = batch_add(&points, &jumps, &indices);

        assert_eq!(actual[0], affine_add(g, g));
        assert_eq!(actual[1], affine_add(g, g));
        assert_eq!(actual[2], None);
        assert_eq!(actual[3], None);
    }

    #[test]
    fn distance_addition_reduces_mod_order() {
        let distance = N.wrapping_sub(&U256::ONE);
        assert_eq!(distance.add_mod(&U256::from_u64(2), &N), U256::ONE);
    }
}
