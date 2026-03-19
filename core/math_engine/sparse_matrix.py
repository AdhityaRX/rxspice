"""Sparse Matrix Operations for SPICE Circuit Simulation.

Implements CSR-format sparse matrix class using scipy.sparse for:
- Matrix creation, modification, and arithmetic
- LU factorization via scipy.sparse.linalg.splu
- Linear system solving (Ax = b)
- Support for complex-valued matrices (AC analysis)

Reference: SRD REQ-SIM-001 (MNA matrix formulation)
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy import sparse
from scipy.sparse import linalg as splinalg
from typing import Optional, Union

Number = Union[float, complex]


class SparseMatrix:
    """Sparse matrix in CSR format for MNA circuit simulation.

    Supports real and complex-valued entries. Designed for efficient
    stamping (incremental element addition) and LU factorization.
    """

    def __init__(self, size: int, dtype: type = float):
        """Create a zero sparse matrix of given size.

        Args:
            size: Matrix dimension (creates size x size matrix).
            dtype: Data type — float for DC/transient, complex for AC.
        """
        self.size = size
        self.dtype = dtype
        self._mat: sparse.lil_matrix = sparse.lil_matrix((size, size), dtype=dtype)
        self._csr_cache: Optional[sparse.csr_matrix] = None
        self._lu_cache: Optional[splinalg.SuperLU] = None

    def _invalidate_cache(self) -> None:
        self._csr_cache = None
        self._lu_cache = None

    def add(self, row: int, col: int, value: Number) -> None:
        """Add value to element at (row, col). Used for MNA stamping."""
        if value == 0:
            return
        self._mat[row, col] += value
        self._invalidate_cache()

    def set(self, row: int, col: int, value: Number) -> None:
        """Set element at (row, col) to value."""
        self._mat[row, col] = value
        self._invalidate_cache()

    def get(self, row: int, col: int) -> Number:
        """Get element at (row, col)."""
        return self._mat[row, col]

    def to_csr(self) -> sparse.csr_matrix:
        """Convert to CSR format (cached)."""
        if self._csr_cache is None:
            self._csr_cache = self._mat.tocsr()
        return self._csr_cache

    def to_dense(self) -> NDArray:
        """Convert to dense numpy array."""
        return self._mat.toarray()

    def copy(self) -> SparseMatrix:
        """Create a deep copy."""
        new = SparseMatrix(self.size, self.dtype)
        new._mat = self._mat.copy()
        return new

    def reset(self) -> None:
        """Zero out all entries."""
        self._mat = sparse.lil_matrix((self.size, self.size), dtype=self.dtype)
        self._invalidate_cache()

    def lu_factorize(self) -> splinalg.SuperLU:
        """Compute LU factorization PA = LU (cached).

        Returns:
            SuperLU object for efficient repeated solves.
        """
        if self._lu_cache is None:
            csr = self.to_csr()
            self._lu_cache = splinalg.splu(csr.tocsc())
        return self._lu_cache

    def solve(self, rhs: NDArray) -> NDArray:
        """Solve Ax = b using LU factorization.

        Args:
            rhs: Right-hand side vector b.

        Returns:
            Solution vector x.
        """
        lu = self.lu_factorize()
        return lu.solve(rhs)

    def multiply(self, vec: NDArray) -> NDArray:
        """Matrix-vector multiplication A * v."""
        return self.to_csr().dot(vec)

    def add_matrix(self, other: SparseMatrix) -> SparseMatrix:
        """Return new matrix = self + other."""
        result = SparseMatrix(self.size, self.dtype)
        result._mat = self._mat + other._mat
        return result

    def scale(self, factor: Number) -> SparseMatrix:
        """Return new matrix = factor * self."""
        result = SparseMatrix(self.size, self.dtype)
        result._mat = self._mat * factor
        return result

    def resize(self, new_size: int) -> None:
        """Resize matrix, preserving existing entries."""
        if new_size == self.size:
            return
        new_mat = sparse.lil_matrix((new_size, new_size), dtype=self.dtype)
        min_size = min(self.size, new_size)
        new_mat[:min_size, :min_size] = self._mat[:min_size, :min_size]
        self._mat = new_mat
        self.size = new_size
        self._invalidate_cache()

    @property
    def nnz(self) -> int:
        """Number of non-zero entries."""
        return self._mat.nnz

    def __repr__(self) -> str:
        return f"SparseMatrix(size={self.size}, dtype={self.dtype.__name__}, nnz={self.nnz})"
