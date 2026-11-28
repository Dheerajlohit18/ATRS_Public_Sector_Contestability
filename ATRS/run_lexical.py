"""Execute every code cell locally and retain rich outputs in a valid notebook."""
import os
from pathlib import Path
import nbformat
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output


def main():
    project = Path(__file__).resolve().parent
    os.chdir(project)
    os.environ.setdefault('MPLBACKEND', 'Agg')
    notebook = nbformat.read(project / 'ATRS_0.2.2_Source.ipynb', as_version=4)
    shell = InteractiveShell.instance()
    execution_count = 0
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != 'code':
            continue
        execution_count += 1
        with capture_output(stdout=True, stderr=True, display=True) as captured:
            result = shell.run_cell(cell.source, store_history=False)
        cell.outputs = []
        for stream_name in ['stdout', 'stderr']:
            value = getattr(captured, stream_name)
            if value:
                cell.outputs.append(nbformat.v4.new_output('stream', name=stream_name, text=value))
        for output in captured.outputs:
            cell.outputs.append(nbformat.v4.new_output('display_data', data=output.data, metadata=output.metadata))
        cell.execution_count = execution_count
        if result.error_before_exec or result.error_in_exec:
            print(captured.stdout)
            print(captured.stderr)
            raise RuntimeError(f'Notebook cell {index} failed')
        print(f'Completed code cell {execution_count}', flush=True)
    notebook.metadata['execution_method'] = 'Local IPython in-process execution with captured rich display outputs'
    target = project / 'ATRS_0.2.2_Local_Executed.ipynb'
    nbformat.write(notebook, target)
    print(f'Executed notebook saved to {target.name}')


if __name__ == '__main__':
    main()
