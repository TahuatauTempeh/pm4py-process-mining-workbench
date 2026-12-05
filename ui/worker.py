# runs heavy pm4py computations in a background thread so the gui never freezes

import threading


class BackgroundTaskRunner:
    """executes blocking functions off the tkinter main thread and marshals callbacks."""

    # constructor
    def __init__(self, root_widget):
        # attributes
        self._root = root_widget
        self._is_busy = False

    # getters
    def is_busy(self):
        return self._is_busy

    # methods
    def run_task(
        self,
        task_function,
        on_success=None,
        on_error=None,
        on_status=None,
        on_finally=None,
    ):
        """launch task_function(status_callback) on a daemon worker thread."""
        if self._is_busy:
            if on_status is not None:
                on_status("Another operation is currently running. Please wait...")
            return False

        self._is_busy = True

        def thread_safe_status(message):
            if on_status is not None:
                self._root.after(0, lambda msg=message: on_status(msg))

        def worker():
            try:
                result = task_function(thread_safe_status)
            except Exception as error:
                captured_error = error
                self._root.after(
                    0,
                    lambda: self._finish_with_error(
                        captured_error, on_error, on_finally
                    ),
                )
            else:
                self._root.after(
                    0,
                    lambda: self._finish_with_success(
                        result, on_success, on_finally
                    ),
                )

        worker_thread = threading.Thread(target=worker, daemon=True)
        worker_thread.start()
        return True

    def _finish_with_success(self, result, on_success, on_finally):
        self._is_busy = False
        try:
            if on_success is not None:
                on_success(result)
        finally:
            if on_finally is not None:
                on_finally()

    def _finish_with_error(self, error, on_error, on_finally):
        self._is_busy = False
        try:
            if on_error is not None:
                on_error(error)
        finally:
            if on_finally is not None:
                on_finally()
