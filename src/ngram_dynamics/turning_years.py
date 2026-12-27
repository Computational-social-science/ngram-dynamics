"""Describe strict takeovers and sustained leads in verified edition archives."""

from temporal_rank.turning import classify_pair


def archive_support(directories, terms, start_year, endpoint):
    """Measure both directions with the caller's edition order and calendar."""
    from temporal_rank.turning import terminal_support
    from .panel import check_compatibility, read_pairs

    archives, versions = [], {}
    for folder in directories:
        meta, levels = read_pairs(folder, [terms], start_year, endpoint)
        archives.append(meta)
        series = levels["/".join(terms)]
        versions[meta["corpus"]] = {year: classify_pair(a, b, terms)
                                     for year, (a, b) in series.items()}
    check_compatibility(archives)
    return dict(schema="date-support/1", archives=archives, directions={
        t: terminal_support(versions, start_year=start_year, end_year=endpoint,
                            terms=terms, leader=t) for t in terms})
