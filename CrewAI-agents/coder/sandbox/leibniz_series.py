"""
Calculate the first 1,000,000 terms of the Leibniz series:

    1 - 1/3 + 1/5 - 1/7 + ...

and multiply the total by 4 (an approximation of pi).
"""


def leibniz_series(num_terms: int) -> float:
    """Return the sum of the first `num_terms` terms of the series."""
    total = 0.0
    for i in range(num_terms):
        term = (-1) ** i / (2 * i + 1)
        total += term
    return total


def main() -> None:
    num_terms = 1_000_000

    series_sum = leibniz_series(num_terms)
    result = series_sum * 4

    print(f"Number of terms:            {num_terms:,}")
    print(f"Sum of the first {num_terms:,} terms: {series_sum:.10f}")
    print(f"Total multiplied by 4:      {result:.10f}")
    print(f"Actual value of pi:         {3.141592653589793:.10f}")
    print(f"Difference from pi:         {abs(result - 3.141592653589793):.2e}")


if __name__ == "__main__":
    main()