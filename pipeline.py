#!/usr/bin/env python3
"""
Daily UK Lead Pipeline Orchestrator
Runs: Scout → Researcher → Profiler → Coordinator
"""
import asyncio
import json
import sys
from datetime import date
from pathlib import Path

# Add stages to path
sys.path.insert(0, str(Path(__file__).parent / "stages"))

from stages.scout import Scout
from stages.researcher import Researcher
from stages.profiler import Profiler
from stages.coordinator import Coordinator
from config_loader import load_config


async def run_pipeline(config: dict, target_leads: int = 10, run_date: str = None):
    """Run the full 4-stage pipeline."""
    run_date = run_date or str(date.today())
    print(f"\n{'='*60}")
    print(f"[>>] DAILY UK LEAD PIPELINE -- {run_date}")
    print(f"{'='*60}\n")
    
    # Clean up expired search cache entries
    try:
        from stages.search import BraveSearch
        dummy = BraveSearch(config)
        removed = dummy.cleanup_expired_cache()
        if removed > 0:
            print(f"  [OK] Search cache cleanup: removed {removed} expired entries")
    except Exception as e:
        print(f"  [!] Search cache cleanup failed: {e}")
    
    # Update config with run params
    config['pipeline']['target_leads'] = target_leads
    config['pipeline']['run_date'] = run_date
    
    # STAGE 1: SCOUT
    print("\n" + ">>"*10 + " STAGE 1: SCOUT " + "<<"*10)
    scout = Scout(config)
    scout.output_dir = Path("outputs") / run_date
    scout.output_dir.mkdir(exist_ok=True, parents=True)
    try:
        scout_output = await scout.run()
    except Exception as e:
        print(f"  [X] Stage 1 (Scout) failed: {e}")
        print(f"  [!] Pipeline aborted after Scout stage")
        return
    
    if not scout_output.get('signals'):
        print("[X] No signals found. Exiting.")
        return
    
    # STAGE 2: RESEARCHER
    print("\n" + ">>"*10 + " STAGE 2: RESEARCHER " + "<<"*10)
    researcher = Researcher(config)
    researcher.output_dir = Path("outputs") / run_date
    researcher.output_dir.mkdir(exist_ok=True, parents=True)
    try:
        researcher_output = await researcher.run(scout_output)
    except Exception as e:
        print(f"  [X] Stage 2 (Researcher) failed: {e}")
        print(f"  [!] Pipeline aborted after Researcher stage; Scout output preserved")
        return
    
    if not researcher_output.get('researched_leads'):
        print("[X] No leads researched. Exiting.")
        return
    
    # STAGE 3: PROFILER
    print("\n" + ">>"*10 + " STAGE 3: PROFILER " + "<<"*10)
    profiler = Profiler(config)
    profiler.output_dir = Path("outputs") / run_date
    profiler.output_dir.mkdir(exist_ok=True, parents=True)
    try:
        profiler_output = await profiler.run(researcher_output)
    except Exception as e:
        print(f"  [X] Stage 3 (Profiler) failed: {e}")
        print(f"  [!] Pipeline aborted after Profiler stage; Scout + Researcher output preserved")
        return
    
    if not profiler_output.get('profiled_leads'):
        print("[X] No leads profiled. Exiting.")
        return
    
    # STAGE 4: COORDINATOR
    print("\n" + ">>"*10 + " STAGE 4: COORDINATOR " + "<<"*10)
    coordinator = Coordinator(config)
    coordinator.output_dir = Path("outputs") / run_date
    coordinator.output_dir.mkdir(exist_ok=True, parents=True)
    try:
        final_output = await coordinator.run(profiler_output)
    except Exception as e:
        print(f"  [X] Stage 4 (Coordinator) failed: {e}")
        print(f"  [!] Pipeline aborted after Coordinator stage; Scout + Researcher + Profiler output preserved")
        return
    
    print(f"\n{'='*60}")
    print(f"[OK] PIPELINE COMPLETE -- {run_date}")
    print(f"{'='*60}")
    
    # Export leads to date-organized directories
    from scripts.export_leads import export_all_dates
    export_all_dates()
    
    return final_output


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Daily UK Lead Pipeline")
    parser.add_argument('--leads', type=int, default=10, help='Target number of leads')
    parser.add_argument('--date', type=str, help='Run date (YYYY-MM-DD)')
    parser.add_argument('--stage', choices=['scout', 'researcher', 'profiler', 'coordinator', 'all'], default='all', help='Run specific stage')
    parser.add_argument('--config', type=str, default='config.yaml', help='Config file path')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    if args.stage == 'all':
        asyncio.run(run_pipeline(config, args.leads, args.date))
    elif args.stage == 'scout':
        scout = Scout(config)
        asyncio.run(scout.run())
    elif args.stage == 'researcher':
        # Need scout output
        scout_file = Path("outputs") / f"{args.date or date.today()}_scout.json"
        if scout_file.exists():
            with open(scout_file) as f:
                scout_output = json.load(f)
            researcher = Researcher(config)
            asyncio.run(researcher.run(scout_output))
        else:
            print(f"[X] Scout output not found: {scout_file}")
    elif args.stage == 'profiler':
        researcher_file = Path("outputs") / f"{args.date or date.today()}_researcher.json"
        if researcher_file.exists():
            with open(researcher_file) as f:
                researcher_output = json.load(f)
            profiler = Profiler(config)
            asyncio.run(profiler.run(researcher_output))
        else:
            print(f"[X] Researcher output not found: {researcher_file}")
    elif args.stage == 'coordinator':
        profiler_file = Path("outputs") / f"{args.date or date.today()}_profiler.json"
        if profiler_file.exists():
            with open(profiler_file) as f:
                profiler_output = json.load(f)
            coordinator = Coordinator(config)
            asyncio.run(coordinator.run(profiler_output))
        else:
            print(f"[X] Profiler output not found: {profiler_file}")


if __name__ == "__main__":
    main()