import numpy as np
# change_ts = [*np.linspace(0,30,3+1)][:-1]
# print(change_ts)

spikes = [
    (1.0, 1.0, 0),
    (1.2, 1.1, 0),
    (1.2, 2.1, 1),
    (1.3, 0.9, 1),
]

def combine_close_spikes(all_spikes):
    valid_spikes = set()
    invalid_spike_is = set()
    DIST_LIMIT = 0.5
    for i,(x1,y1,rot1) in enumerate(all_spikes[:-1]):
        if i in invalid_spike_is: continue
        close_spikes = []
        for j,(x2,y2,rot2) in enumerate(all_spikes[i+1:]):
            if i+j+1 in invalid_spike_is: continue
            if ( (x2-x1)**2 + (y2-y1)**2 )**0.5 < DIST_LIMIT:
                invalid_spike_is |= {i+j+1}
                close_spikes += [[x2,y2,rot2]]
        if close_spikes:
            close_spikes += [[x1,y1,rot1]]
            close_spikes = np.array(close_spikes)
            print(close_spikes)
            avg_x = np.average(close_spikes[:,0])
            avg_y = np.average(close_spikes[:,1])
            vals,counts = np.unique(close_spikes[:,2], return_counts=True)
            rot_mode = vals[np.argmax(counts)]
            valid_spikes |= {(avg_x,avg_y,rot_mode)}
        else:
            valid_spikes |= {(x1,y1,rot1)}
    
    return valid_spikes

print(combine_close_spikes(spikes))