# CAD Overhead sperimentale

File per simulazione, controllo geometrico e provini su banco. Pericoloso usare questo telaio o le dime come fissaggio sospeso prima delle verifiche richieste.

- STEP sotto `cad/step` e assieme sotto `assembly`.
- STL sotto `cad/stl`, campioni sotto `test_samples`, 3MF in `cad/3mf`.
- `cad/source/parameters.json` è il set di quote rigenerabile.
- Python parametrico in `robochess/robotics/printed_frame.py` e `robochess/robotics/printed_cad.py`.
- Dalla radice del progetto, con CadQuery 2.8, avviare `python -m scripts.printed_overhead export --config hardware/overhead/full_3d_printed/cad/source/parameters.json --out cartella`.

Consultare i rapporti in `docs/overhead`.
