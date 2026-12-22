#!/usr/bin/env python3
from __future__ import annotations
import json, os, shutil, subprocess, sys, traceback
from pathlib import Path
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.resolve()
PAYLOAD=HERE/'PACKAGE_08_PAYLOAD'
STAMP=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
BACKUP=ROOT/'PROJECT_CONTROL'/'backups'/f'pre_stage08_final_integration_{STAMP}'
REPORT=ROOT/'PROJECT_CONTROL'/'STAGE08_UPDATE_INTEGRATION_REPORT.json'
DB=ROOT/'database'/'behzad_ai.sqlite3'


def main():
    result={'package':'PACKAGE_08_UPDATE','stage':8,'started_at_utc':datetime.now(timezone.utc).isoformat(),
      'project_root':str(ROOT),'database_path':str(DB),'database_modified':False,'migrations_added':False,
      'files_installed':[],'files_backed_up':[],'steps':{},'errors':[],'stage_status':'IN_PROGRESS'}
    originals={}
    try:
      if not (ROOT/'src'/'core'/'database.py').is_file(): raise RuntimeError('Run installer from extracted package folder directly under BEHZAD_AI; src/core/database.py not found.')
      if not DB.is_file(): raise RuntimeError(f'Central SQLite database not found: {DB}')
      if not PAYLOAD.is_dir(): raise RuntimeError('PACKAGE_08_PAYLOAD missing')
      BACKUP.mkdir(parents=True,exist_ok=False)
      # SQLite online backup through the project's single database gateway.
      sys.path.insert(0,str(ROOT))
      from src.core.database import Database
      settings_path=DB
      backup_db=Database(settings_path).backup(BACKUP/'database')
      result['database_backup']=str(backup_db)
      result['steps']['database_backup']='PASS'
      for src in sorted(PAYLOAD.rglob('*')):
        if not src.is_file(): continue
        rel=src.relative_to(PAYLOAD); dst=ROOT/rel
        # Preserve the live Termux component ledger; merge verified runtime facts below.
        if rel.as_posix()=='PROJECT_CONTROL/STAGE08_LOCAL_INSTALL_STATUS.json' and dst.exists():
          continue
        dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.exists():
          b=BACKUP/'files'/rel; b.parent.mkdir(parents=True,exist_ok=True)
          shutil.copy2(dst,b); originals[dst]=b
          result['files_backed_up'].append(str(rel))
        else: originals[dst]=None
        shutil.copy2(src,dst); result['files_installed'].append(str(rel))
      result['steps']['payload_install']='PASS'
      # Validate the central schema and current real-source coverage; no schema writes.
      db=Database(DB)
      health=db.health_check()
      if not health.get('ok'): raise RuntimeError(f'Central database health failed: {health}')
      result['database_health']=health
      rows=db.execute("SELECT name FROM sqlite_master WHERE type='table'")
      tables={x['name'] for x in rows}
      required={'market_observations','quant_ai_sentiment_artifacts'}
      result['required_tables']={x:(x in tables) for x in sorted(required)}
      if not required.issubset(tables): raise RuntimeError('Required Stage 08 integration tables are missing; no parallel database or guessed migration was created.')
      inv=db.execute("SELECT COUNT(*) AS n FROM market_observations")
      result['market_observation_count']=int(inv[0]['n'])
      # Persist a grouped inventory so the next real-source mapping is evidence-based.
      from src.ai_ecosystem.project_integration import Stage08ProjectIntegration
      integration=Stage08ProjectIntegration(database_path=DB, project_root=ROOT)
      source_inventory=integration.source_inventory()
      result['source_inventory']=source_inventory
      if int(source_inventory.get('observation_count',-1)) != result['market_observation_count']:
          raise RuntimeError('Source inventory count does not match the central market_observations count.')
      result['source_acceptance']='AWAITING_SOURCE_MAPPING' if result['market_observation_count'] else 'AWAITING_SOURCE'
      result['steps']['central_database_contract']='PASS'
      result['steps']['source_inventory']='PASS'
      # Runtime dependency evidence (the NLTK dependencies just installed by operator are verified here).
      import importlib.metadata as md
      import importlib
      runtime={}
      for module,dist in [('networkx','networkx'),('gymnasium','gymnasium'),('plotly','plotly'),
                          ('nltk','nltk'),('regex','regex'),('joblib','joblib'),('tqdm','tqdm')]:
        try:
          m=importlib.import_module(module)
          runtime[module]={'state':'INSTALLED','version':md.version(dist),'import':'PASS','smoke_test':'NOT_RUN'}
          if module=='networkx':
            graph=m.Graph(); graph.add_edge('A','B')
            assert m.shortest_path(graph,'A','B')==['A','B']
          elif module=='gymnasium':
            env=m.make('CartPole-v1'); env.reset(seed=7); env.step(0); env.close()
          elif module=='plotly':
            import json as _json
            import plotly.graph_objects as _go
            _json.loads(_go.Figure(data=[_go.Scatter(x=[1,2],y=[2,3])]).to_json())
          elif module=='nltk':
            assert m.wordpunct_tokenize('BEHZAD AI 08')
          elif module=='regex':
            assert m.search(r'AI[0-9]+','AI08')
          elif module=='joblib':
            import tempfile as _tempfile
            with _tempfile.TemporaryDirectory() as _td:
              _p=Path(_td)/'probe.joblib'; m.dump({'ok':True},_p); assert m.load(_p)=={'ok':True}
          elif module=='tqdm':
            assert list(m.tqdm([1,2],disable=True))==[1,2]
          runtime[module]['smoke_test']='PASS'
        except Exception as exc:
          runtime[module]={'state':'MISSING_OR_IMPORT_FAILED','import':'FAIL','smoke_test':'FAIL','error':f'{type(exc).__name__}: {exc}'}
      result['runtime_component_probe']=runtime
      if any(x['import']!='PASS' or x.get('smoke_test')!='PASS' for x in runtime.values()): raise RuntimeError('One or more Stage 08 runtime dependencies failed import or smoke test.')
      result['steps']['runtime_dependencies']='PASS'
      # Unit/integration tests. They use isolated test DBs and do not claim live-source acceptance.
      tests=[ROOT/'tests'/'test_stage08_ai_ecosystem.py',ROOT/'tests'/'test_stage08_unified.py',ROOT/'tests'/'test_stage08_project_integration.py']
      if not all(p.is_file() for p in tests): raise RuntimeError('Stage 08 test files missing after installation')
      test_env=os.environ.copy()
      test_env['PYTHONPATH']=os.pathsep.join([str(ROOT),str(ROOT/'tests'),str(ROOT/'src'),test_env.get('PYTHONPATH','')]).rstrip(os.pathsep)
      proc=subprocess.run([sys.executable,'-m','pytest','-q',*[str(p) for p in tests]],cwd=ROOT,text=True,capture_output=True,env=test_env)
      result['tests']={'returncode':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr}
      if proc.returncode: raise RuntimeError('Stage 08 unified/integration tests failed')
      result['steps']['unit_and_integration_tests']='PASS'
      # Refresh the local component ledger with the confirmed runtime evidence.
      status_path=ROOT/'PROJECT_CONTROL'/'STAGE08_LOCAL_INSTALL_STATUS.json'
      if status_path.is_file():
        if status_path not in originals:
          b=BACKUP/'files'/status_path.relative_to(ROOT); b.parent.mkdir(parents=True,exist_ok=True)
          shutil.copy2(status_path,b); originals[status_path]=b
          result['files_backed_up'].append(str(status_path.relative_to(ROOT)))
        status=json.loads(status_path.read_text(encoding='utf-8'))
        name_to_id={'networkx':'AI08-02-009','gymnasium':'AI08-08-001','plotly':'AI08-14-003','nltk':'AI08-06-003'}
        for c in status.get('components',[]):
          for mod,cid in name_to_id.items():
            if c.get('id')==cid:
              c['installation_state']='INSTALLED'; c['version']=runtime[mod]['version']
              c['verification_evidence']=f'import {mod}: PASS; version verified during final integration'
              c['verified_environment']=str(sys.executable)
        status['runtime_dependencies']={k:v for k,v in runtime.items()}
        counts={}
        for c in status.get('components',[]): counts[c.get('installation_state','UNKNOWN')]=counts.get(c.get('installation_state','UNKNOWN'),0)+1
        status['summary']=counts
        status['last_verified_at_utc']=datetime.now(timezone.utc).isoformat()
        status['final_integration_report']=str(REPORT)
        status_path.write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        result['steps']['component_ledger_refresh']='PASS'
      result['infrastructure_acceptance']='AWAITING_INFRASTRUCTURE'
      result['stage_status']='IN_PROGRESS'
      result['database_modified']=False
      result['migrations_added']=False
      result['finished_at_utc']=datetime.now(timezone.utc).isoformat()
      result['steps']['overall']='PASS_WITH_SOURCE_AND_INFRASTRUCTURE_GATES_OPEN'
      REPORT.parent.mkdir(parents=True,exist_ok=True)
      REPORT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
      print('PACKAGE_08_UPDATE: PASS')
      print('BACKUP:',BACKUP)
      print('REPORT:',REPORT)
      print('TESTS:',proc.stdout.strip())
      print('MARKET_OBSERVATIONS:',result['market_observation_count'])
      print('SOURCE_ACCEPTANCE:',result['source_acceptance'])
      print('INFRASTRUCTURE_ACCEPTANCE:',result['infrastructure_acceptance'])
      print('STAGE_STATUS: IN_PROGRESS')
      return 0
    except Exception as exc:
      result['errors'].append({'error':repr(exc),'traceback':traceback.format_exc()})
      for dst,b in reversed(list(originals.items())):
        try:
          if b is None: dst.unlink(missing_ok=True)
          elif b.exists(): dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(b,dst)
        except Exception as restore_exc: result['errors'].append({'restore_error':str(dst),'detail':repr(restore_exc)})
      result['rollback']='FILES_RESTORED'
      result['finished_at_utc']=datetime.now(timezone.utc).isoformat()
      try:
        REPORT.parent.mkdir(parents=True,exist_ok=True); REPORT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
      except Exception: pass
      print('PACKAGE_08_UPDATE: FAIL')
      print('ERROR:',repr(exc))
      print('ROLLBACK: FILES_RESTORED')
      print('BACKUP:',BACKUP if BACKUP.exists() else 'NOT_CREATED')
      print('REPORT:',REPORT)
      return 1

if __name__=='__main__': raise SystemExit(main())
