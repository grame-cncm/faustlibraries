#  linearalgebra.lib 

Linear Algebra library. Its official prefix is `la`.

This library provides mathematical tools for matrix and vector operations
in Faust. It includes basic arithmetic, dot products, outer products, matrix inversion,
determinant computation, and utilities for linear transformations and numerical analysis.

This library adds some new linear algebra functions:

`determinant`

`minor`

`inverse`

`transpose2`

`matMul` matrix multiplication

`identity`

`diag`

How does it work? An `NxM` matrix can be flattened into a bus `si.bus(N*M)`. These buses can be passed to functions as long as `N` and sometimes `M` (if the matrix need not be square) are passed too.

A linear system can be solved without inverting its matrix (see *Linear Systems*).

#### Some things to think about going forward

##### Implications for ML in Faust

Next step of making a "Dense"/"Linear" layer from machine learning.
Where in the libraries should `ReLU` go?
What about 3D tensors instead of 2D matrices? Image convolutions take place on 3D tensors shaped `HxWxC`.

#####Design of matMul

Currently the design is `matMul(J, K, L, M, leftHandMat, rightHandMat)` where `leftHandMat` is `JxK` and `rightHandMat` is `LxM`.

It would also be neat to have `matMul(J, K, rightHandMat, L, M, leftHandMat)`.

Then a "packed" matrix could be consistently stored as a combination of a 2-channel "header" `N, M` and the values `si.bus(N*M)`.

This would ultimately enable `result = packedLeftHand : matMul(packedRightHand);` for the equivalent numpy code: `result = packedLeftHand @ packedRightHand;`.

#### References

* [https://github.com/grame-cncm/faustlibraries/blob/master/linearalgebra.lib](https://github.com/grame-cncm/faustlibraries/blob/master/linearalgebra.lib)

----

### `(la.)determinant`

Calculates the determinant of a bus that represents
an `NxN` matrix.

#### Usage
```
si.bus(N*N) : determinant(N) : _
```

Where:

* `N`: the size of each axis of the matrix.

#### Test
```
la = library("linearalgebra.lib");
determinant_test = (1, 2, 3, 4) : la.determinant(2);
determinant_3_test = (2, 0, 1, 1, 3, 2, 1, 1, 4) : la.determinant(3);
determinant_4_test = (2, 0, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 0, 5, 1, 1) : la.determinant(4);
```

----

### `(la.)minor`

A utility for finding the matrix minor when inverting a matrix.
It returns the determinant of the submatrix formed by deleting the row at
index `ROW` and column at index `COL`.
The following implementation doesn't work but looks simple.
```
minor(N, ROW, COL) = par(r, N, par(c, N, select2((ROW==r)||(COL==c),_,!))) : determinant(N-1);
```

#### Usage
```
si.bus(N*N) : minor(N, ROW, COL) : _
```

Where:

* `N`: the size of each axis of the matrix.
* `ROW`: the selected position on 0th dimension of the matrix (`0 <= ROW < N`)
* `COL`: the selected position on the 1st dimension of the matrix (`0 <= COL < N`)

#### Test
```
la = library("linearalgebra.lib");
minor_test = (1, 2, 3,
              0, 4, 5,
              7, 8, 9) : la.minor(3, 1, 1);
```

#### References

* [https://en.wikipedia.org/wiki/Minor_(linear_algebra)#First_minor](https://en.wikipedia.org/wiki/Minor_(linear_algebra)#First_minor)

----

### `(la.)inverse`

Inverts a matrix. The incoming bus represents an `NxN` matrix.
Note, this is an unsafe operation since not all matrices are invertible.

#### Usage
```
si.bus(N*N) : inverse(N) : si.bus(N*N)
```

Where:

* `N`: the size of each axis of the matrix.

#### Test
```
la = library("linearalgebra.lib");
inverse_test = (4, 7,
                2, 6) : la.inverse(2);
inverse_3_test = (2, 0, 1, 1, 3, 2, 1, 1, 4) : la.inverse(3);
inverse_4_test = (2, 0, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 0, 5, 1, 1) : la.inverse(4);
inverse_solve_test = (A : la.inverse(3)), (A, (1, 2, 3) : la.matMul(3, 3, 3, 1))
    : la.matMul(3, 3, 3, 1)
with { A = (2, 0, 1, 1, 3, 2, 1, 1, 4); };
```

----

### `(la.)transpose2`

Transposes an `NxM` matrix stored in row-major order, resulting
in an `MxN` matrix stored in row-major order.

#### Usage
```
si.bus(N*M) : transpose2(N, M) : si.bus(M*N)
```

Where:

* `N`: the number of rows in the input matrix
* `M`: the number of columns in the input matrix

#### Test
```
la = library("linearalgebra.lib");
transpose2_test = (1, 2, 3,
                   4, 5, 6) : la.transpose2(2, 3);
```

----

### `(la.)matMul`

Multiply a `JxK` matrix (mat1) and an `LxM` matrix (mat2) to produce a `JxM` matrix.
Note that `K==L`.
Both matrices should use row-major order.
In terms of numpy, this function is `mat1 @ mat2`.

#### Usage
```
matMul(J, K, L, M, si.bus(J*K), si.bus(L*M)) : si.bus(J*M)
```

Where:

* `J`: the number of rows in `mat1`
* `K`: the number of columns in `mat1`
* `L`: the number of rows in `mat2`
* `M`: the number of columns in `mat2`

#### Test
```
la = library("linearalgebra.lib");
matMul_test = (1, 2,
               3, 4),
              (5, 6,
               7, 8) : la.matMul(2, 2, 2, 2);
```

----

### `(la.)identity`

Creates an `NxN` identity matrix.

#### Usage
```
identity(N) : si.bus(N*N)
```

Where:

* `N`: The size of each axis of the identity matrix.

#### Test
```
la = library("linearalgebra.lib");
identity_test = la.identity(3);
```

----

### `(la.)diag`

Creates a diagonal matrix of size `NxN` with specified
values along the diagonal.

#### Usage
```
si.bus(N) : diag(N) : si.bus(N*N)
```

Where:

* `N`: The size of each axis of the matrix.

#### Test
```
la = library("linearalgebra.lib");
diag_test = (1, 2, 3) : la.diag(3);
```

## Linear Systems

Linear systems whose matrix and right-hand sides are given on buses, in row-major
order: their entries may be constants, controls or signals. The elimination is
unrolled at compile time, without loop or table at run time, and the pivots are chosen
again at every sample. Nothing tests the matrix: a singular one gives infinite or
undefined values.

----

### `(la.)solve`

The solution `x` of `A x = b` for an `n x n` matrix `A`: the `n*n` entries of `A` in
row-major order, then the `n` entries of `b`, give the `n` entries of `x`. Up to
`n = 3` the solution is written in closed form (Cramer's rule) with a single division;
beyond, by Gaussian elimination with partial pivoting. The pivot is the entry of
largest magnitude of its column, so its choice follows the scale of the rows: write
equations of comparable sizes.

#### Usage

```
si.bus(n*n), si.bus(n) : solve(n) : si.bus(n)
```

Where:

* `n`: the size of the system (constant numerical expression)

#### Test
```
ba = library("basics.lib");
la = library("linearalgebra.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
solve_test = (2, 1, 1, 3), (os.tosc(110), os.tosc(170)) : la.solve(2);
solve_1_test = 4, os.tosc(110) : la.solve(1);
solve_3_test = (2, 0, 1, 1, 3, 2, 1, 1, 4), (os.tosc(110), os.tosc(170), os.tosc(230)) : la.solve(3);
solve_4_test = (0, 2, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 2, 5, 1, 1), (os.tosc(110), os.tosc(170), os.tosc(230), os.tosc(290)) : la.solve(4);
solve_slider_test = (hslider("solve:a", 2, 1.5, 4, 0.01), hslider("solve:b", 1, -1, 1, 0.01), hslider("solve:c", 1, -1, 1, 0.01), hslider("solve:d", 3, 1.5, 4, 0.01)), (os.tosc(110), os.tosc(170)) : la.solve(2);
solve_modulated_test = (tri, 1, 0, 2, 1, 1 - tri, 1, 0, 0, 1, 2, tri, 1, 0, 1, 3), (os.tosc(110), os.tosc(170), os.tosc(230), os.tosc(290)) : la.solve(4) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
```

----

### `(la.)linsolve`

The solution `X` of `A X = B` for an `n x n` matrix `A` and `m` right-hand sides, the
columns of `B`: the `n*n` entries of `A`, then the `n*m` entries of `B`, both in
row-major order, give the `n*m` entries of `X` in row-major order. Gaussian elimination
with partial pivoting whatever `n`, written so that its block diagram stays small:
each stage is a route and a column of small blocks, and the index of the pivot row is
computed once per column. As in `solve`, the choice of the pivot follows the scale of
the rows.

#### Usage

```
si.bus(n*n), si.bus(n*m) : linsolve(n, m) : si.bus(n*m)
```

Where:

* `n`: the size of the system (constant numerical expression)
* `m`: the number of right-hand sides (constant numerical expression)

#### Test
```
ba = library("basics.lib");
la = library("linearalgebra.lib");
ma = library("maths.lib");
os = library("oscillators.lib");
linsolve_test = (2, 0, 1, 1, 3, 2, 1, 1, 4), (os.tosc(110), 0, 2, os.tosc(170), 3, -1) : la.linsolve(3, 2);
linsolve_1_test = 4, (os.tosc(110), os.tosc(170)) : la.linsolve(1, 2);
linsolve_4_test = (0, 2, 1, 3, 1, 3, 2, 0, 1, 1, 4, 2, 2, 5, 1, 1), (os.tosc(110), os.tosc(170), os.tosc(230), os.tosc(290)) : la.linsolve(4, 1);
linsolve_modulated_test = (tri, 1, 0, 2, 1, 1 - tri, 1, 0, 0, 1, 2, tri, 1, 0, 1, 3), (os.tosc(110), 1, os.tosc(170), 0, os.tosc(230), -1, os.tosc(290), 2) : la.linsolve(4, 2) with { P = int(ma.SR/10); tri = 1 - abs(2*ba.period(P)/P - 1); };
```
