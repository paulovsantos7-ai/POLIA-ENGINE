"""Linux: QProcess owns this PID; exec preserves it and sets a private session."""
import os,sys
if __name__=='__main__':
    if len(sys.argv)<2:sys.exit(2)
    try:
        os.setsid();os.environ.setdefault("PYTHONUNBUFFERED","1");os.execvp(sys.argv[1],sys.argv[1:])
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(127)
