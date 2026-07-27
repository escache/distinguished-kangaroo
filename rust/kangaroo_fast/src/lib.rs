use crypto_bigint::{
    modular::runtime_mod::{DynResidue, DynResidueParams},
    U256,
};
use pyo3::{exceptions::PyValueError, prelude::*};

const P: U256 =
    U256::from_be_hex("FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F");

type F = DynResidue<4>;
type PointWords = (u64, u64, u64, u64, u64, u64, u64, u64);
type XWords = (u64, u64, u64, u64);

#[derive(Clone, Copy)]
struct Point {
    x: F,
    y: F,
}

fn params() -> DynResidueParams<4> {
    DynResidueParams::new(&P)
}

fn field(value: U256, params: DynResidueParams<4>) -> F {
    F::new(&value, params)
}

fn field_u64(value: u64, params: DynResidueParams<4>) -> F {
    field(U256::from_u64(value), params)
}

fn point_from_tuple(value: PointWords, params: DynResidueParams<4>) -> Point {
    let (x3, x2, x1, x0, y3, y2, y1, y0) = value;
    Point {
        x: field(U256::from_words([x0, x1, x2, x3]), params),
        y: field(U256::from_words([y0, y1, y2, y3]), params),
    }
}

fn point_to_tuple(point: Point) -> PointWords {
    let x = point.x.retrieve().to_words();
    let y = point.y.retrieve().to_words();
    (x[3], x[2], x[1], x[0], y[3], y[2], y[1], y[0])
}

fn finish_add(a: Point, b: Point, numerator: F, inverse: F) -> Point {
    let slope = numerator * inverse;
    let x3 = slope * slope - a.x - b.x;
    let y3 = slope * (a.x - x3) - a.y;
    Point { x: x3, y: y3 }
}

fn affine_add(a: Point, b: Point, params: DynResidueParams<4>) -> Option<Point> {
    let zero = F::zero(params);
    if a.x == b.x {
        if a.y + b.y == zero {
            return None;
        }
        let denominator = a.y + a.y;
        let inverse = denominator.invert().0;
        let numerator = field_u64(3, params) * a.x * a.x;
        return Some(finish_add(a, a, numerator, inverse));
    }
    let denominator = b.x - a.x;
    let inverse = denominator.invert().0;
    let numerator = b.y - a.y;
    Some(finish_add(a, b, numerator, inverse))
}

fn batch_add(
    points: &[Option<Point>],
    jumps: &[Point],
    indices: &[usize],
    params: DynResidueParams<4>,
) -> Vec<Option<Point>> {
    let zero = F::zero(params);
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
            numerators.push(field_u64(3, params) * a.x * a.x);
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
    let mut product = F::one(params);
    for denominator in &denominators {
        product *= *denominator;
        prefix.push(product);
    }
    let mut inverse = product.invert().0;
    for i in (0..denominators.len()).rev() {
        let before = if i == 0 {
            F::one(params)
        } else {
            prefix[i - 1]
        };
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
    distances: Vec<u128>,
    jumps: Vec<u128>,
    jump_points: Vec<Point>,
    dp_bits: u8,
    herd_tag: u8,
    use_negation: bool,
    params: DynResidueParams<4>,
}

#[pymethods]
impl KangarooHerd {
    #[new]
    #[pyo3(signature = (points, distances, jumps, jump_points, dp_bits, herd_tag, use_negation=true))]
    fn new(
        points: Vec<Option<PointWords>>,
        distances: Vec<u128>,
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
        let params = params();
        Ok(Self {
            points: points
                .into_iter()
                .map(|point| point.map(|value| point_from_tuple(value, params)))
                .collect(),
            distances,
            jumps,
            jump_points: jump_points
                .into_iter()
                .map(|value| point_from_tuple(value, params))
                .collect(),
            dp_bits,
            herd_tag,
            use_negation,
            params,
        })
    }

    fn step(&mut self) -> Vec<(XWords, u128, u8)> {
        let mask = self.jumps.len() - 1;
        let mut indices = Vec::with_capacity(self.points.len());
        for (index, point) in self.points.iter().enumerate() {
            if let Some(point) = point {
                let x = point.x.retrieve().to_words();
                let jump_index = (x[0] as usize) & mask;
                self.distances[index] = self.distances[index].wrapping_add(self.jumps[jump_index]);
                indices.push(index);
            }
        }
        let mut lane_jumps = vec![self.jump_points[0]; self.points.len()];
        for (index, point) in self.points.iter().enumerate() {
            if point.is_some() {
                let words = point.unwrap().x.retrieve().to_words();
                lane_jumps[index] = self.jump_points[(words[0] as usize) & mask];
            }
        }
        let updated = batch_add(&self.points, &lane_jumps, &indices, self.params);
        self.points = updated;

        let mut hits = Vec::new();
        for (index, point) in self.points.iter().enumerate() {
            let Some(point) = point else { continue };
            let words = point.x.retrieve().to_words();
            let distinguished = self.dp_bits == 0
                || (self.dp_bits <= 64 && (words[3] >> (64 - self.dp_bits as u32)) == 0);
            if distinguished {
                let x = U256::from_words(words);
                let key = if self.use_negation {
                    let neg = P.wrapping_sub(&x);
                    let key = if neg < x { neg } else { x };
                    key.to_words()
                } else {
                    words
                };
                hits.push((
                    (key[0], key[1], key[2], key[3]),
                    self.distances[index],
                    self.herd_tag,
                ));
            }
        }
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
    let params = params();
    let a = a.map(|point| point_from_tuple(point, params));
    let b = b.map(|point| point_from_tuple(point, params));
    match (a, b) {
        (None, point) | (point, None) => point.map(point_to_tuple),
        (Some(a), Some(b)) => affine_add(a, b, params).map(point_to_tuple),
    }
}

#[pymodule]
fn kangaroo_fast(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<KangarooHerd>()?;
    m.add_function(wrap_pyfunction!(point_add, m)?)?;
    Ok(())
}
