import contextlib
import io
import unittest
from unittest.mock import patch
from minilang.cli import main


class CLITests(unittest.TestCase):
    def test_run_returns_language_result_to_process_boundary(self):
        stdout=io.StringIO()
        with patch('minilang.cli.Path.read_text',return_value='int main(){ return -1; }'):
            with contextlib.redirect_stdout(stdout):
                code=main(['run','negative.ml'])
        self.assertEqual(code,-1)
        self.assertEqual(stdout.getvalue(),'')

    def test_ui_dispatches_to_loopback_workbench(self):
        with patch('minilang.web.serve') as serve:
            self.assertEqual(main(['ui','--port','9123']),0)
        serve.assert_called_once_with(port=9123,open_browser=True)

    def test_ui_rejects_invalid_port(self):
        with self.assertRaises(SystemExit):
            main(['ui','--port','70000'])


if __name__=='__main__': unittest.main()
