"""Run a scan from local CSV inputs."""
import argparse
import json
from pathlib import Path
import sys
import yaml
from .data import load_folder, timestamp
from .engine import screen

def main(argv=None):
    parser=argparse.ArgumentParser(description="KStock-Lab offline research screen")
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--as-of",required=True,help="ISO 8601 datetime with UTC offset")
    parser.add_argument("--config",type=Path,default=Path("configs/default.yaml"))
    parser.add_argument("--mode",choices=["demo","research"],default="demo")
    parser.add_argument("--output",type=Path,help="JSON report destination")
    args=parser.parse_args(argv)
    try:
        config=yaml.safe_load(args.config.read_text(encoding="utf-8"))
        report=screen(*load_folder(args.data),timestamp(args.as_of),config,args.mode)
        encoded=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)
        if args.output:
            args.output.parent.mkdir(parents=True,exist_ok=True)
            args.output.write_text(encoded+"\n",encoding="utf-8")
        else:
            print(encoded)
        return 0
    except (ValueError,KeyError,TypeError,OSError,yaml.YAMLError) as exc:
        print(f"Scan aborted; no selection: {exc}",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
