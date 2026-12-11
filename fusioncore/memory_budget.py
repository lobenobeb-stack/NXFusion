"""Diagnostic arithmetic for the documented Persona 3 Reload memory case."""
GIB=1024**3

def region_budget(alias_bytes,requested_bytes,occupied_bytes=0,leave_bytes=0,alignment=4096):
    values=(alias_bytes,requested_bytes,occupied_bytes,leave_bytes,alignment)
    if any(type(v) is not int or v<0 or v>=2**64 for v in values) or not alias_bytes or not requested_bytes or not alignment or alignment&(alignment-1):raise ValueError('Invalid region parameters')
    # Worst-case remaining space ignoring fragmentation: an upper bound only.
    remaining=max(0,alias_bytes-occupied_bytes-leave_bytes)
    upper_bound=remaining//alignment*alignment
    return {'alias_bytes':alias_bytes,'requested_bytes':requested_bytes,'upper_bound_bytes':upper_bound,'fits_upper_bound':requested_bytes<=upper_bound,'actual_contiguous_range_known':False,'automatic_patch':False}

def p3r_documented_budget():
    return region_budget(0x118000000,62*GIB)
