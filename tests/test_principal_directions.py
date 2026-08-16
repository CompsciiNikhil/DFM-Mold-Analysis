from analysis.direction_candidates import (
    generate_principal_directions,
)


def main():

    directions = generate_principal_directions()

    print("\nPRINCIPAL DIRECTIONS")
    print("--------------------")
    print(f"Directions generated : {len(directions)}")
    print(f"Dimensions           : {directions.shape[1]}")

    for i, direction in enumerate(
        directions,
        start=1,
    ):
        print(
            f"{i}. "
            f"[{direction[0]: .1f}, "
            f"{direction[1]: .1f}, "
            f"{direction[2]: .1f}]"
        )


if __name__ == "__main__":
    main()