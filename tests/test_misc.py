from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import numpy as np
import pytest

from contourpy import _remove_z_mask, contour_generator

if TYPE_CHECKING:
    from numpy.typing import ArrayLike


def test_nan() -> None:
    # Test that the nan used by contourpy is numpy.nan.
    cont_gen = contour_generator(z=[[0, 1], [1, 0]], line_type="ChunkCombinedNan")
    lines = cont_gen.lines(0.5)
    assert lines[0][0] is not None
    assert np.all(np.isnan(lines[0][0][2, :]))


def test_remove_z_mask() -> None:
    zlist: ArrayLike = [[1.0, 2.0], [3.0, 4.0]]

    zz, mask = _remove_z_mask(zlist)
    assert isinstance(zz, np.ndarray)
    assert mask is None

    zarr = np.asarray(zlist)
    zz, mask = _remove_z_mask(zarr)
    assert isinstance(zz, np.ndarray)
    assert mask is None

    z = np.ma.array(zlist, mask=[[0, 0], [0, 0]])  # type: ignore[arg-type]
    zz, mask = _remove_z_mask(zarr)
    assert isinstance(zz, np.ndarray)
    assert mask is None

    z = np.ma.array(zlist, mask=[[1, 0], [0, 0]])  # type: ignore[arg-type]
    zz, mask = _remove_z_mask(z)
    assert isinstance(zz, np.ndarray)
    assert isinstance(mask, np.ndarray)
    assert mask.dtype == bool
    np.testing.assert_array_equal(mask, [[True, False], [False, False]])

    z = [[1.0, np.nan], [2.0, np.inf]]
    zz, mask = _remove_z_mask(z)
    assert isinstance(zz, np.ndarray)
    assert isinstance(mask, np.ndarray)
    assert mask.dtype == bool
    np.testing.assert_array_equal(mask, [[False, True], [False, True]])

    z = np.ma.array(zlist, mask=[[1, 0], [0, 0]])  # type: ignore[arg-type]
    z[1][1] = np.nan
    zz, mask = _remove_z_mask(z)
    assert isinstance(zz, np.ndarray)
    assert isinstance(mask, np.ndarray)
    assert mask.dtype == bool
    np.testing.assert_array_equal(mask, [[True, False], [False, True]])


@pytest.mark.skipif(sys.platform == "emscripten", reason="Cannot start threads on emscripten")
@pytest.mark.parametrize("name", ["serial", "threaded"])
def test_concurrent_calls_on_shared_generator(name: str) -> None:
    # Calling lines()/filled() from several threads on one generator must not corrupt memory.
    import threading

    z = np.random.default_rng(0).random((60, 60))
    gen = contour_generator(z=z, name=name)
    expected_lines = gen.lines(0.5)
    expected_filled = gen.filled(0.4, 0.6)
    errors: list[Exception] = []

    def work() -> None:
        try:
            for _ in range(20):
                for a, b in zip(gen.lines(0.5), expected_lines):
                    np.testing.assert_array_equal(a, b)
                for a, b in zip(gen.filled(0.4, 0.6)[0], expected_filled[0]):
                    np.testing.assert_array_equal(a, b)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=work) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
