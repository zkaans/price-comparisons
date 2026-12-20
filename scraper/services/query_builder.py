def build_search_query(product: dict) -> str:

    name = product["name"].strip()
    specs = product.get("specs") or {}

    model_name = name.casefold()

    parts = [name]

    if "macbook" in model_name:

        if specs.get("ram"):
            parts.append(f'{specs["ram"]} RAM')

        ssd = specs.get("ssd") or specs.get("storage")

        if ssd:
            parts.append(f"{ssd} SSD")

    elif "playstation" in model_name:

        edition = specs.get("edition")

        if edition:
            parts.append(str(edition))

        if specs.get("storage"):
            parts.append(str(specs["storage"]))

    elif specs.get("storage"):

        parts.append(str(specs["storage"]))

    return " ".join(parts)