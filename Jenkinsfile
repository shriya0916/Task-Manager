pipeline {
  agent any
  triggers { githubPush() }   // also enable "GitHub hook trigger" in the job
  environment {
    IMAGE = "YOUR_DOCKERHUB_USER/task-manager"
    TAG   = "${env.BUILD_NUMBER}"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Build & Test') {
      steps {
        sh '''
          python3 -m venv .venv
          . .venv/bin/activate
          pip install -q -r app/requirements.txt
          pytest tests --cov=app --junitxml=report.xml
        '''
      }
      post { always { junit 'report.xml' } }
    }
    stage('Docker Build') {
      steps { sh 'docker build -t $IMAGE:$TAG -t $IMAGE:latest .' }
    }
    stage('Push') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                         usernameVariable: 'U', passwordVariable: 'P')]) {
          sh '''
            echo "$P" | docker login -u "$U" --password-stdin
            docker push $IMAGE:$TAG
            docker push $IMAGE:latest
          '''
        }
      }
    }
    stage('Deploy') {
      when { branch 'main' }
      steps {
        sh 'kubectl -n taskapp set image deployment/task-app web=$IMAGE:$TAG'
        sh 'kubectl -n taskapp rollout status deployment/task-app'
      }
    }
  }
}
