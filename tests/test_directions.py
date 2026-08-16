import numpy as np

from parting_line.directions import fibonacci_directions


def main():
    directions = fibonacci_directions(500)

    lengths = np.linalg.norm(directions, axis=1)

    print("\nDIRECTION TEST")
    print("--------------")
    print(f"Directions generated : {len(directions)}")
    print(f"Direction dimensions : {directions.shape[1]}")
    print(f"Minimum length       : {lengths.min():.6f}")
    print(f"Maximum length       : {lengths.max():.6f}")


if __name__ == "__main__":
    main()