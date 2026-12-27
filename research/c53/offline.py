import sys
def gate(event,args):
    if event=='sqlite3.connect': raise RuntimeError('SQL excluded by C53')
    if event=='socket.connect' and isinstance(args[1],tuple) and args[1][0] not in ('localhost','127.0.0.1','::1'):
        raise OSError('Offline C53 check')
sys.addaudithook(gate)
