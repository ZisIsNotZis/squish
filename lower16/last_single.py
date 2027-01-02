from last import options,ROOT,json,Pool,attempt
if __name__=='__main__':
    opts={key:x for key,x in options(True) if key[:2] in [(2,1),(3,1),(4,0),(5,0),(6,0),(7,0)]}
    cases=list(dict.fromkeys(opts.values()))
    with Pool(10) as pool:
        results=pool.map(attempt,[(x,6,250000,'cadical195') for x in cases],chunksize=1)
    data={''.join(map(str,key)):cases.index(x) for key,x in opts.items()}
    print(len(cases),[(k,i) for k,i in data.items() if results[i]['status']!='SAT'])
    (ROOT/'last_single.json').write_text(json.dumps(dict(options=data,results=results),indent=1)+'\n')
