"""Danger Animation 9.1 Blood Turbo. Native resolution, adaptive CPU sampling, optional HDR studio grade."""
import json, sys
import danger8

if __name__ == '__main__':
    try:
        if sys.argv[1:2] in (['render'], ['frame']):
            if not any(x.split('=')[0] in ('--quality','--samples','--spatial','--fast') for x in sys.argv):
                sys.argv.extend(['--quality','studio'])
            if not any(x.split('=')[0]=='--look' for x in sys.argv):
                sys.argv.extend(['--look','studio'])
        danger8.main()
    except (TypeError,ValueError,RuntimeError,OSError,KeyError) as exc:
        print(json.dumps(dict(ok=False,error=str(exc))),file=sys.stderr)
        sys.exit(2)
