from flask import Flask
from learning import learning
app=Flask(__name__)
app.register_blueprint(learning)
if __name__=='__main__': app.run(port=5000)
